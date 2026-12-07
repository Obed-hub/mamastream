"""
Google Web Search Indexing API Auto-Submitter for mama.stream.
Uses Cloud Run's built-in service account (or optional GOOGLE_INDEXING_KEY_JSON)
to submit up to 200 priority URLs/day after the daily 15:30 UTC sync.
"""
import datetime
import json
import logging
import os
import re
import sqlite3
from typing import Dict, Any, List
import httpx

logger = logging.getLogger("mama.stream.indexing")

INDEXING_ENDPOINT = "https://indexing.googleapis.com/v3/urlNotifications:publish"
INDEXING_SCOPE = "https://www.googleapis.com/auth/indexing"
METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/"
    f"service-accounts/default/token?scopes={INDEXING_SCOPE}"
)


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-") or "artist"


def _get_indexing_token() -> str | None:
    """Get OAuth2 access token with indexing scope from optional JSON env or Cloud Run metadata."""
    key_json = os.getenv("GOOGLE_INDEXING_KEY_JSON", "").strip()
    if key_json:
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import Request

            info = json.loads(key_json)
            creds = service_account.Credentials.from_service_account_info(
                info, scopes=[INDEXING_SCOPE]
            )
            creds.refresh(Request())
            return creds.token
        except Exception as ex:
            logger.warning(f"[IndexingAPI] Service account JSON token failed: {ex}")

    try:
        r = httpx.get(
            METADATA_TOKEN_URL,
            headers={"Metadata-Flavor": "Google"},
            timeout=4.0,
        )
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as ex:
        logger.warning(f"[IndexingAPI] Metadata token unavailable: {ex}")
    return None


def build_daily_priority_urls(db_path: str, limit: int = 180) -> List[str]:
    """Build today's priority URL batch (core hubs + rotating artists/songs/albums)."""
    urls = [
        "https://mama.stream/",
        "https://mama.stream/spotify-royalty-calculator",
        "https://mama.stream/most-streamed-songs-on-spotify",
        "https://mama.stream/spotify-top-artists",
        "https://mama.stream/spotify-artist-stats",
        "https://mama.stream/spotify-monthly-listeners",
        "https://mama.stream/most-streamed-albums-on-spotify",
        "https://mama.stream/spotify-stream-counter",
        "https://mama.stream/spotify-billions-club",
        "https://mama.stream/spotify-wrapped-2026",
        "https://mama.stream/how-to-see-spotify-wrapped",
        "https://mama.stream/apple-music-wrapped-2026",
        "https://mama.stream/kworb-alternative",
        "https://mama.stream/spotify-global-top-100",
        "https://mama.stream/billboard-hot-100-spotify",
        "https://mama.stream/youtube-music-charts",
        "https://mama.stream/spotify-vs-youtube-payouts",
        "https://mama.stream/how-many-streams-to-go-platinum",
        "https://mama.stream/most-streamed-female-artists-on-spotify",
        "https://mama.stream/most-streamed-kpop-artists-on-spotify",
        "https://mama.stream/spotify-viral-songs-today",
    ]
    if not os.path.exists(db_path):
        return urls[:limit]

    day_num = datetime.datetime.now(datetime.timezone.utc).timetuple().tm_yday
    remaining = max(0, limit - len(urls))

    try:
        conn = sqlite3.connect(db_path, timeout=10.0)
        # Prioritize strongest artist pages (richest content) before deep song pages
        offset_art = (day_num * 40) % 500
        art_rows = conn.execute(
            "SELECT name FROM artists WHERE total_streams > 0 ORDER BY total_streams DESC LIMIT ? OFFSET ?",
            (remaining, offset_art),
        ).fetchall()
        for (name,) in art_rows:
            urls.append(f"https://mama.stream/artist/{_slugify(name)}-spotify-streams")
        conn.close()
    except Exception as ex:
        logger.warning(f"[IndexingAPI] DB URL build error: {ex}")

    return urls[:limit]


def submit_daily_urls_to_google(db_path: str, limit: int = 180) -> Dict[str, Any]:
    """Submit up to `limit` priority URLs (max 200/day quota) to Google Indexing API."""
    token = _get_indexing_token()
    if not token:
        return {
            "status": "skipped",
            "reason": "No Google Indexing API OAuth token available (local dev or missing scope).",
            "submitted": 0,
        }

    urls = build_daily_priority_urls(db_path, limit=min(limit, 195))
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    ok_count = 0
    err_count = 0
    last_error = None

    with httpx.Client(timeout=10.0) as client:
        for url in urls:
            try:
                resp = client.post(
                    INDEXING_ENDPOINT,
                    headers=headers,
                    json={"url": url, "type": "URL_UPDATED"},
                )
                if resp.status_code == 200:
                    ok_count += 1
                else:
                    err_count += 1
                    last_error = f"HTTP {resp.status_code}: {resp.text[:180]}"
                    if resp.status_code in (401, 403, 429):
                        break
            except Exception as ex:
                err_count += 1
                last_error = str(ex)

    logger.info(f"[IndexingAPI] Submitted={ok_count}, Errors={err_count}, LastErr={last_error}")
    return {
        "status": "ok" if ok_count > 0 else "error",
        "submitted": ok_count,
        "errors": err_count,
        "last_error": last_error,
    }
