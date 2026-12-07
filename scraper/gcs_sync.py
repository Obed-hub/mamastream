"""
Lightweight Google Cloud Storage (GCS) persistence for SQLite on Cloud Run.
Uses Cloud Run's built-in metadata server + httpx (zero extra dependencies).
When GCS_BUCKET is unset (e.g. local dev), all calls safely no-op.
"""
import gzip
import os
import sqlite3
import logging
import httpx

logger = logging.getLogger("mama.stream.gcs")

METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/"
    "service-accounts/default/token"
)


def _get_access_token() -> str | None:
    try:
        r = httpx.get(METADATA_TOKEN_URL, headers={"Metadata-Flavor": "Google"}, timeout=3.0)
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception:
        pass
    return None


def download_db_from_gcs(db_path: str, bucket: str | None = None, obj_name: str = "spotify_kworb.db") -> bool:
    """Download SQLite DB from GCS on Cloud Run startup if present; otherwise seed GCS with local DB."""
    bucket = bucket or os.getenv("GCS_BUCKET", "").strip()
    if not bucket:
        return False

    token = _get_access_token()
    if not token:
        logger.warning("[GCS] No GCP metadata token available; skipping GCS download.")
        return False

    # Prefer compressed snapshot (spotify_kworb.db.gz) when available for 3-4x faster restore
    for candidate_obj, is_gz in ((f"{obj_name}.gz", True), (obj_name, False)):
        url = f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{candidate_obj}?alt=media"
        try:
            with httpx.stream("GET", url, headers={"Authorization": f"Bearer {token}"}, timeout=180.0) as resp:
                if resp.status_code == 200:
                    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
                    tmp_path = f"{db_path}.tmp"
                    if is_gz:
                        gz_tmp = f"{db_path}.tmp.gz"
                        with open(gz_tmp, "wb") as f:
                            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                                f.write(chunk)
                        with gzip.open(gz_tmp, "rb") as f_in, open(tmp_path, "wb") as f_out:
                            while True:
                                buf = f_in.read(4 * 1024 * 1024)
                                if not buf:
                                    break
                                f_out.write(buf)
                        os.remove(gz_tmp)
                    else:
                        with open(tmp_path, "wb") as f:
                            for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                                f.write(chunk)
                    # Verify integrity before replacing baked DB, and remove any stale WAL/SHM sidecars
                    chk = sqlite3.connect(tmp_path)
                    ok = chk.execute("PRAGMA quick_check").fetchone()
                    chk.close()
                    if not ok or ok[0] != "ok":
                        logger.warning(f"[GCS] Downloaded {candidate_obj} failed integrity check ({ok}); keeping baked DB.")
                        os.remove(tmp_path)
                        continue
                    for sidecar in (f"{db_path}-wal", f"{db_path}-shm"):
                        if os.path.exists(sidecar):
                            os.remove(sidecar)
                    os.replace(tmp_path, db_path)
                    logger.info(f"[GCS] Restored {candidate_obj} from gs://{bucket}/{candidate_obj}")
                    return True
                elif resp.status_code == 404 and not is_gz:
                    logger.info(f"[GCS] gs://{bucket}/{obj_name} not found yet; seeding initial DB...")
                    if os.path.exists(db_path):
                        return upload_db_to_gcs(db_path, bucket=bucket, obj_name=obj_name)
        except Exception as ex:
            logger.warning(f"[GCS] Download failed for {candidate_obj}: {ex}")
    return False


def upload_db_to_gcs(db_path: str, bucket: str | None = None, obj_name: str = "spotify_kworb.db") -> bool:
    """Checkpoint SQLite WAL and upload the latest DB snapshot to GCS."""
    bucket = bucket or os.getenv("GCS_BUCKET", "").strip()
    if not bucket or not os.path.exists(db_path):
        return False

    token = _get_access_token()
    if not token:
        logger.warning("[GCS] No GCP metadata token available; skipping GCS upload.")
        return False

    # Checkpoint WAL so all committed daily updates are inside the main .db file
    try:
        conn = sqlite3.connect(db_path, timeout=15.0)
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
        conn.close()
    except Exception as ex:
        logger.warning(f"[GCS] WAL checkpoint warning: {ex}")

    gz_obj = f"{obj_name}.gz"
    upload_url = f"https://storage.googleapis.com/upload/storage/v1/b/{bucket}/o?uploadType=media&name={gz_obj}"
    try:
        with open(db_path, "rb") as f:
            raw_data = f.read()
        gz_data = gzip.compress(raw_data, compresslevel=6)
        resp = httpx.post(
            upload_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/gzip",
            },
            content=gz_data,
            timeout=180.0,
        )
        if resp.status_code in (200, 201):
            logger.info(f"[GCS] Uploaded {len(gz_data) / (1024*1024):.1f} MB to gs://{bucket}/{gz_obj}")
            return True
        logger.warning(f"[GCS] Upload returned HTTP {resp.status_code}: {resp.text[:200]}")
    except Exception as ex:
        logger.warning(f"[GCS] Upload failed: {ex}")
    return False
