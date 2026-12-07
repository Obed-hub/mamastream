"""
Standalone daily Kworb scraper + GCS sync for GitHub Actions (or local cron).

Flow:
1. Download latest spotify_kworb.db.gz from GCS into data/spotify_kworb.db.
2. Run UltimateScraper (tracks + daily streams) and TrackCountUpdater.reconcile_from_db().
3. Sync exact Kworb monthly listeners (listeners.html, listeners2.html, listeners3.html).
4. Checkpoint WAL, verify SQLite integrity (PRAGMA quick_check), stream-compress to .db.gz.
5. Resumable 4 MiB chunked upload back to gs://<GCS_BUCKET>/spotify_kworb.db.gz.
"""

import gzip
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scraper.config import SQLITE_DB_PATH
from scraper.kworb_scraper import KworbScraper
from scraper.storage import StorageEngine
from scraper.track_count_updater import TrackCountUpdater
from scraper.ultimate_scraper import UltimateScraper


def _get_gcs_token() -> str:
    """Resolve OAuth access token from env, GOOGLE_APPLICATION_CREDENTIALS, metadata server, or gcloud CLI."""
    for env_key in ("GCS_ACCESS_TOKEN", "GOOGLE_OAUTH_ACCESS_TOKEN"):
        tok = os.getenv(env_key, "").strip()
        if tok:
            return tok
    creds_file = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    if creds_file and os.path.exists(creds_file):
        from google.oauth2 import service_account
        import google.auth.transport.requests

        creds = service_account.Credentials.from_service_account_file(
            creds_file,
            scopes=["https://www.googleapis.com/auth/devstorage.read_write"],
        )
        creds.refresh(google.auth.transport.requests.Request())
        return creds.token
    try:
        r = httpx.get(
            "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
            headers={"Metadata-Flavor": "Google"},
            timeout=2.0,
        )
        if r.status_code == 200:
            return r.json().get("access_token", "")
    except Exception:
        pass
    return subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def download_db(bucket: str, db_path: str, token: str) -> None:
    """Download and verify spotify_kworb.db.gz from GCS."""
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    gz_tmp = f"{db_path}.download.gz"
    db_tmp = f"{db_path}.download.tmp"
    url = f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/spotify_kworb.db.gz?alt=media"
    print(f"[GCS] Downloading gs://{bucket}/spotify_kworb.db.gz ...")
    with httpx.stream("GET", url, headers={"Authorization": f"Bearer {token}"}, timeout=180.0) as resp:
        resp.raise_for_status()
        with open(gz_tmp, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                f.write(chunk)

    with gzip.open(gz_tmp, "rb") as f_in, open(db_tmp, "wb") as f_out:
        shutil.copyfileobj(f_in, f_out, length=4 * 1024 * 1024)
    os.remove(gz_tmp)

    chk = sqlite3.connect(db_tmp)
    ok = chk.execute("PRAGMA quick_check").fetchone()
    chk.close()
    if not ok or ok[0] != "ok":
        os.remove(db_tmp)
        raise RuntimeError(f"Downloaded DB failed PRAGMA quick_check: {ok}")

    for sidecar in (f"{db_path}-wal", f"{db_path}-shm"):
        if os.path.exists(sidecar):
            os.remove(sidecar)
    os.replace(db_tmp, db_path)
    print(f"[GCS] Restored {db_path} ({os.path.getsize(db_path) / (1024 * 1024):.1f} MB)")


def sync_kworb_monthly_listeners(db_path: str) -> int:
    """Fetch Kworb top ~7,500 monthly listeners and update matching artists."""
    pages = [
        "https://kworb.net/spotify/listeners.html",
        "https://kworb.net/spotify/listeners2.html",
        "https://kworb.net/spotify/listeners3.html",
    ]
    row_re = re.compile(
        r'<a[^>]+href="artist/([^"]+)_songs\.html"[^>]*>([^<]+)</a>.*?</td>\s*<td[^>]*>([\d,]+)</td>',
        re.S,
    )
    by_id: dict[str, int] = {}
    by_name: dict[str, int] = {}

    with httpx.Client(
        timeout=25.0,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
    ) as client:
        for url in pages:
            try:
                r = client.get(url)
                if r.status_code != 200:
                    continue
                for aid, name, listeners_str in row_re.findall(r.text):
                    val = int(listeners_str.replace(",", ""))
                    by_id[aid.strip()] = val
                    by_name[name.strip().lower()] = val
            except Exception as ex:
                print(f"[Listeners] Failed {url}: {ex}")

    if not by_id:
        print("[Listeners] Warning: 0 rows fetched from Kworb listeners pages.")
        return 0

    conn = sqlite3.connect(db_path, timeout=30.0)
    rows = conn.execute("SELECT id, name FROM artists").fetchall()
    updates = []
    for aid, name in rows:
        val = by_id.get(aid) or by_name.get((name or "").strip().lower())
        if val:
            updates.append((val, aid))
    if updates:
        conn.executemany("UPDATE artists SET monthly_listeners = ? WHERE id = ?", updates)
        conn.commit()
    conn.close()
    print(f"[Listeners] Synced real Kworb monthly listeners for {len(updates)} artists.")
    return len(updates)


def upload_db(bucket: str, db_path: str, token: str) -> None:
    """Checkpoint SQLite WAL, verify integrity, stream-gzip, and upload in 4 MiB chunks."""
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    ok = conn.execute("PRAGMA quick_check").fetchone()
    conn.close()
    if not ok or ok[0] != "ok":
        raise RuntimeError(f"Pre-upload DB failed PRAGMA quick_check: {ok}")

    gz_path = f"{db_path}.gz"
    with open(db_path, "rb") as f_in, gzip.open(gz_path, "wb", compresslevel=6) as f_out:
        shutil.copyfileobj(f_in, f_out, length=4 * 1024 * 1024)

    size = os.path.getsize(gz_path)
    print(f"[GCS] Compressed {gz_path}: {size / (1024 * 1024):.2f} MB")

    init_url = (
        f"https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o"
        "?uploadType=resumable&name=spotify_kworb.db.gz"
    )
    init_headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/gzip",
        "X-Upload-Content-Length": str(size),
    }
    with httpx.Client(timeout=120.0) as client:
        r = client.post(init_url, headers=init_headers)
        r.raise_for_status()
        upload_url = r.headers["Location"]
        chunk_size = 4 * 1024 * 1024
        uploaded = 0
        with open(gz_path, "rb") as f:
            while uploaded < size:
                chunk = f.read(chunk_size)
                end = uploaded + len(chunk) - 1
                resp = client.put(
                    upload_url,
                    content=chunk,
                    headers={
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {uploaded}-{end}/{size}",
                    },
                )
                if resp.status_code not in (200, 201, 308):
                    raise RuntimeError(f"GCS chunk upload failed at {uploaded}: {resp.status_code} {resp.text[:200]}")
                uploaded += len(chunk)
    print(f"[GCS] Uploaded gs://{bucket}/spotify_kworb.db.gz successfully.")


def main() -> None:
    bucket = os.getenv("GCS_BUCKET", "mama-stream-data-2069").strip()
    limit = int(os.getenv("SCRAPE_LIMIT", "100"))
    workers = int(os.getenv("SCRAPE_WORKERS", "6"))
    token = _get_gcs_token()

    download_db(bucket, SQLITE_DB_PATH, token)

    storage = StorageEngine(db_path=SQLITE_DB_PATH)
    kworb = KworbScraper()
    print(f"[Scraper] Running UltimateScraper (limit={limit}, workers={workers}) ...")
    UltimateScraper(storage=storage, max_workers=workers).run(limit=limit)

    print("[Scraper] Reconciling track counts from DB ...")
    TrackCountUpdater(storage=storage, kworb=kworb).reconcile_from_db()

    sync_kworb_monthly_listeners(SQLITE_DB_PATH)

    # Refresh token right before upload in case scrape took several minutes
    token = _get_gcs_token()
    upload_db(bucket, SQLITE_DB_PATH, token)


if __name__ == "__main__":
    main()
