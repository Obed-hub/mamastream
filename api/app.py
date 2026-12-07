import os
import re
import json
import time
import asyncio
import datetime
import logging
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import httpx

logger = logging.getLogger("mama.stream")
from typing import Optional, List, Dict, Any, Tuple
from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse, JSONResponse, FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from collections import OrderedDict
from pathlib import Path

from scraper.kworb_scraper import KworbScraper
from scraper.spotify_scraper import SpotifyScraper
from scraper.storage import StorageEngine
from scraper.live_monitor import LiveMonitor
from scraper.african_music import AfricanMusicEngine
from scraper.chartmasters_scraper import ChartMastersScraper
from scraper.comparator import ArtistComparator
from scraper.firebase_sync import FirebaseDatabaseSync
from scraper.analytics_extras import SpotifyRoyaltyCalculator, ALL_TIME_AFRICAN_ALBUMS
from scraper.seo_milestones import MilestoneRadar, FASTEST_TO_ONE_BILLION, SEO_KEYWORD_DEMAND_DATA, STREAMING_FAQS
from scraper.audiomack_scraper import AudiomackScraper
from scraper.youtube_scraper import YouTubeMusicScraper
from scraper.album_scraper import AlbumScraper
from scraper.universal_search import UniversalSearchEngine
from scraper.db_sync import run_full_db_sync
from scraper.track_count_updater import TrackCountUpdater
from scraper.gcs_sync import download_db_from_gcs, upload_db_to_gcs
from scraper.google_indexing import submit_daily_urls_to_google
from scraper.config import BASE_DIR, SQLITE_DB_PATH
from api.seo_pages import router as seo_pages_router

app = FastAPI(
    title="mama.stream API",
    description="Real-time music streaming intelligence, Spotify Billions Club, African music catalog, and artist analytics at https://mama.stream.",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_SEO_EDGE_CACHE: OrderedDict = OrderedDict()
_SEO_CACHE_TTL = 1800
_SEO_CACHE_MAX = 1000
_SEO_PREFIXES = (
    "/artist/", "/catalog/", "/album/", "/song/",
    "/most-streamed-", "/spotify-", "/apple-music-",
    "/kworb-alternative", "/youtube-music-charts",
    "/billboard-", "/how-many-", "/sitemap",
)
_API_CACHE_PREFIXES = (
    "/api/home/shelves", "/api/artist/", "/api/album/",
    "/api/charts/", "/api/chartmasters/", "/api/billions-club", "/api/african/",
)


@app.middleware("http")
async def edge_cache_middleware(request: Request, call_next):
    path = request.url.path
    if request.method == "GET" and not request.url.query and path.startswith(_SEO_PREFIXES):
        now = time.time()
        cached = _SEO_EDGE_CACHE.get(path)
        if cached and (now - cached[0]) < _SEO_CACHE_TTL:
            _SEO_EDGE_CACHE.move_to_end(path)
            return Response(
                content=cached[1],
                status_code=200,
                media_type=cached[2],
                headers={
                    "Cache-Control": "public, max-age=300, s-maxage=3600, stale-while-revalidate=86400",
                    "X-Edge-Cache": "HIT",
                },
            )

    response = await call_next(request)
    if request.method == "GET" and response.status_code == 200:
        if path.startswith("/static/"):
            response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
        elif path.startswith(_SEO_PREFIXES):
            response.headers.setdefault("Cache-Control", "public, max-age=300, s-maxage=3600, stale-while-revalidate=86400")
            if not request.url.query and "content-encoding" not in response.headers:
                raw_body = b"".join([chunk async for chunk in response.body_iterator])
                ct = response.headers.get("content-type", "text/html; charset=utf-8")
                if raw_body:
                    _SEO_EDGE_CACHE[path] = (time.time(), raw_body, ct)
                    _SEO_EDGE_CACHE.move_to_end(path)
                    while len(_SEO_EDGE_CACHE) > _SEO_CACHE_MAX:
                        _SEO_EDGE_CACHE.popitem(last=False)
                hdrs = dict(response.headers)
                hdrs.pop("content-length", None)
                return Response(content=raw_body, status_code=200, media_type=ct, headers=hdrs)
        elif path.startswith(_API_CACHE_PREFIXES):
            response.headers.setdefault("Cache-Control", "public, max-age=120, s-maxage=1800, stale-while-revalidate=3600")
    return response


# Register GZipMiddleware AFTER edge_cache_middleware so GZip wraps outside it
app.add_middleware(GZipMiddleware, minimum_size=500)

# Instantiate core engines
kworb = KworbScraper()
spotify = SpotifyScraper()
storage = StorageEngine()
african_engine = AfricanMusicEngine(kworb=kworb, spotify=spotify, storage=storage)
chartmasters = ChartMastersScraper()
comparator = ArtistComparator(storage=storage)
fb_sync = FirebaseDatabaseSync(storage=storage)
milestone_radar = MilestoneRadar(db_path=storage.db_path)
audiomack = AudiomackScraper()
youtube = YouTubeMusicScraper()
album_scraper = AlbumScraper(spotify=spotify)
universal_engine = UniversalSearchEngine(storage=storage, spotify=spotify, kworb=kworb, youtube=youtube, audiomack=audiomack)
monitor = LiveMonitor(scraper=kworb, storage=storage, poll_interval=120)
track_updater = TrackCountUpdater(storage=storage, kworb=kworb)

# Connected WebSocket clients
active_websockets: List[WebSocket] = []

def broadcast_live_event(event: dict):
    """Callback when monitor detects a chart update or movement."""
    loop = None
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        pass

    if loop and loop.is_running():
        for ws in active_websockets:
            loop.create_task(ws.send_json(event))

monitor.add_listener(broadcast_live_event)

async def _run_daily_sync_pipeline():
    """Run daily Kworb scrape + DB reconcile + GCS snapshot backup + Google Indexing API ping."""
    from scraper.ultimate_scraper import UltimateScraper
    u_scraper = UltimateScraper(storage=storage, max_workers=6)
    await asyncio.to_thread(u_scraper.run, limit=100)
    await asyncio.to_thread(track_updater.reconcile_from_db)
    await asyncio.to_thread(upload_db_to_gcs, SQLITE_DB_PATH)
    await asyncio.to_thread(submit_daily_urls_to_google, SQLITE_DB_PATH, 180)


async def _daily_track_count_loop():
    """Background loop that runs DB track reconciliation + top artist cache warm-up on startup and discography updates every 24 hours."""
    # 1. Run immediate internal reconcile + warm top 25 artists cache on startup
    try:
        await asyncio.sleep(2)
        track_updater.reconcile_from_db()
        try:
            await asyncio.to_thread(get_home_shelves)
        except Exception:
            pass
        top_arts = storage.get_artists(limit=25)
        for ta in top_arts:
            aid = ta.get("id")
            if aid:
                try:
                    await asyncio.to_thread(get_artist_discography, aid)
                except Exception:
                    pass
    except Exception as e:
        print(f"[TrackUpdater] Startup reconcile/warmup error: {e}")

    if os.getenv("DISABLE_IN_APP_SCRAPER", "").strip().lower() in ("1", "true", "yes"):
        print("[TrackUpdater] DISABLE_IN_APP_SCRAPER is set; skipping in-app daily Kworb scrape loop.")
        return

    # 2. Clock-aligned Kworb daily update loop (Kworb updates around 14:30 - 16:00 UTC)
    last_sync_date = ""
    while True:
        try:
            await asyncio.sleep(1800)  # Check every 30 minutes
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            today_str = now_utc.strftime("%Y-%m-%d")
            if now_utc.hour >= 15 and last_sync_date != today_str:
                print(f"[DailyScheduler] Running scheduled Kworb daily refresh for {today_str}...")
                last_sync_date = today_str
                await _run_daily_sync_pipeline()
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"[DailyScheduler] Daily loop error: {e}")
            await asyncio.sleep(1800)

_daily_task: Optional[asyncio.Task] = None

@app.on_event("startup")
async def startup_event():
    global _daily_task
    # Restore latest DB from GCS if running on Cloud Run with GCS_BUCKET set
    await asyncio.to_thread(download_db_from_gcs, SQLITE_DB_PATH)
    # Ensure fast SQLite indexes exist for 510K+ tracks & 69K+ albums
    try:
        conn = storage._get_connection()
        conn.executescript("""
            CREATE INDEX IF NOT EXISTS idx_tracks_artist_id ON tracks(artist_id);
            CREATE INDEX IF NOT EXISTS idx_tracks_artist_name ON tracks(LOWER(artist_name));
            CREATE INDEX IF NOT EXISTS idx_tracks_total_streams ON tracks(total_streams DESC);
            CREATE INDEX IF NOT EXISTS idx_tracks_daily_streams ON tracks(daily_streams DESC);
            CREATE INDEX IF NOT EXISTS idx_albums_artist_id ON albums(artist_id);
            CREATE INDEX IF NOT EXISTS idx_albums_artist_name ON albums(LOWER(artist_name));
            CREATE INDEX IF NOT EXISTS idx_albums_total_streams ON albums(total_streams DESC);
            CREATE INDEX IF NOT EXISTS idx_artists_total_streams ON artists(total_streams DESC);
        """)
        conn.close()
    except Exception as ex:
        logger.warning(f"[DB] Index creation warning: {ex}")
    # Start live monitor daemon in background unless delegated to external GitHub Actions scraper
    if os.getenv("DISABLE_IN_APP_SCRAPER", "").strip().lower() not in ("1", "true", "yes"):
        monitor.start()
    _daily_task = asyncio.create_task(_daily_track_count_loop())


@app.get("/favicon.ico", include_in_schema=False)
def get_favicon():
    ico_path = BASE_DIR / "static" / "favicon.ico"
    if ico_path.exists():
        return FileResponse(ico_path, media_type="image/x-icon")
    fav_path = BASE_DIR / "static" / "favicon-48.png"
    if fav_path.exists():
        return FileResponse(fav_path, media_type="image/png")
    return Response(status_code=204)

app.include_router(seo_pages_router)

@app.post("/api/sync/daily")
async def trigger_daily_sync_endpoint():
    """Triggered automatically by Google Cloud Scheduler once per day."""
    asyncio.create_task(_run_daily_sync_pipeline())
    return {"status": "started", "message": "Daily Kworb sync + GCS backup + Google Indexing API started."}

@app.post("/api/seo/index-now")
async def trigger_google_indexing_now(limit: int = Query(50, ge=1, le=195)):
    """Manually trigger Google Indexing API submission for today's priority URLs."""
    return await asyncio.to_thread(submit_daily_urls_to_google, SQLITE_DB_PATH, limit)

@app.on_event("shutdown")
def shutdown_event():
    global _daily_task
    monitor.stop()
    if _daily_task:
        _daily_task.cancel()

# --- API Endpoints ---

@app.get("/api/countries")
def get_countries():
    """List all supported countries for Kworb daily/weekly Spotify charts."""
    return kworb.get_available_countries()

@app.get("/api/charts/daily")
def get_daily_chart(
    country: str = Query("global", description="Country code (e.g. global, us, gb, de, br, jp)"),
    fresh: bool = Query(False, description="Bypass cache and scrape fresh data"),
):
    """Fetches Spotify daily chart via Kworb with streaming counts, rank changes, and peak stats."""
    try:
        chart = kworb.get_daily_chart(country=country, use_cache=not fresh)
        # Record into SQLite history
        storage.save_chart_snapshot(chart)
        return chart
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/charts/weekly")
def get_weekly_chart(
    country: str = Query("global", description="Country code"),
    fresh: bool = Query(False, description="Bypass cache"),
):
    """Fetches Spotify weekly chart via Kworb."""
    try:
        return kworb.get_weekly_chart(country=country, use_cache=not fresh)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/charts/spotify-official")
def get_spotify_official_charts():
    """Fetches official live charts directly from charts.spotify.com backend (Top 50 Songs, Albums, Artists)."""
    try:
        charts = spotify.get_public_charts()
        return charts
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/country-charts")
def api_country_charts(
    country: str = Query("ng", description="Country code (e.g. global, ng, za, gh, ke, us, gb)"),
    limit: int = Query(50, ge=5, le=100),
):
    """Fetches daily country charts across Spotify, Apple Music, Shazam, and YouTube."""
    from scraper.country_charts import get_country_charts
    return get_country_charts(country=country, limit=limit)

@app.get("/api/country-charts/matrix")
def api_country_charts_matrix():
    """Returns the #1 song across Spotify, Apple Music, Shazam, and YouTube for each major market."""
    from scraper.country_charts import get_country_matrix
    return get_country_matrix()

@app.get("/api/songs/by-year")
def api_songs_by_year(
    period: str = Query("2024", description="Release year or decade (all, 2025..2010, 2005, 2000, 1990, 1980, 1970)"),
    q: str = Query("", description="Optional artist or song title filter"),
    limit: int = Query(100, ge=10, le=300),
):
    """Returns Spotify most-streamed songs filtered by release year or decade."""
    from scraper.songs_by_year import get_songs_by_year
    return get_songs_by_year(period=period, q=q, limit=limit)

_TOP_ARTISTS_CACHE: Dict[int, Tuple[float, List[Any]]] = {}
_LISTENERS_CACHE: Dict[int, Tuple[float, List[Any]]] = {}

@app.get("/api/artists/top-streamed")
def get_top_streamed_artists(limit: int = Query(100, ge=1, le=1000)):
    """Fetches most streamed artists of all time on Spotify with instant cache & SQLite fallback."""
    now = time.time()
    if limit in _TOP_ARTISTS_CACHE and (now - _TOP_ARTISTS_CACHE[limit][0]) < 1800:
        return _TOP_ARTISTS_CACHE[limit][1]
    import concurrent.futures
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        fut = pool.submit(kworb.get_top_artists, limit=limit)
        data = fut.result(timeout=3.5)
        if data:
            _TOP_ARTISTS_CACHE[limit] = (now, data)
            storage.save_artists_snapshot(data)
            return data
    except Exception:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    rows = storage.get_artists(limit=limit)
    fallback = [
        {
            "rank": i + 1,
            "artist_id": r.get("id") or "",
            "artist_name": r.get("name") or "",
            "total_streams": r.get("total_streams") or 0,
            "daily_streams": r.get("daily_streams") or 0,
            "lead_streams": r.get("total_streams") or 0,
            "solo_streams": 0,
            "feat_streams": 0,
        }
        for i, r in enumerate(rows)
    ]
    _TOP_ARTISTS_CACHE[limit] = (now, fallback)
    return fallback

@app.get("/api/artists/monthly-listeners")
def get_top_monthly_listeners(limit: int = Query(100, ge=1, le=1000)):
    """Fetches top artists by monthly listeners with instant SQLite fallback (<10ms)."""
    now = time.time()
    if limit in _LISTENERS_CACHE and (now - _LISTENERS_CACHE[limit][0]) < 1800:
        return _LISTENERS_CACHE[limit][1]
    import concurrent.futures
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    try:
        fut = pool.submit(kworb.get_top_listeners, limit=limit)
        data = fut.result(timeout=3.5)
        if data:
            _LISTENERS_CACHE[limit] = (now, data)
            storage.save_listeners_snapshot(data)
            return data
    except Exception:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    # Fast SQLite fallback from artist_snapshots or artists table (<5ms)
    try:
        with storage._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT artist_id, artist_name, rank, monthly_listeners, daily_streams
                FROM artist_snapshots
                WHERE metric_type = 'monthly_listeners' AND monthly_listeners > 0
                ORDER BY timestamp DESC, rank ASC
                LIMIT ?
            """, (limit,))
            snap_rows = [dict(r) for r in cur.fetchall()]
            if snap_rows:
                res = [
                    {
                        "rank": r.get("rank") or (i + 1),
                        "artist_id": r.get("artist_id") or "",
                        "artist_name": r.get("artist_name") or "",
                        "monthly_listeners": r.get("monthly_listeners") or 0,
                        "daily_change": r.get("daily_streams") or 0,
                        "peak_rank": r.get("rank") or (i + 1),
                        "peak_listeners": r.get("monthly_listeners") or 0,
                    }
                    for i, r in enumerate(snap_rows)
                ]
                _LISTENERS_CACHE[limit] = (now, res)
                return res
    except Exception:
        pass

    rows = storage.get_artists(limit=limit)
    res = [
        {
            "rank": i + 1,
            "artist_id": r.get("id") or "",
            "artist_name": r.get("name") or "",
            "monthly_listeners": r.get("monthly_listeners") or _lookup_real_monthly_listeners(r.get("id") or "", r.get("name") or ""),
            "daily_change": r.get("daily_streams") or 0,
            "peak_rank": i + 1,
            "peak_listeners": r.get("monthly_listeners") or _lookup_real_monthly_listeners(r.get("id") or "", r.get("name") or ""),
        }
        for i, r in enumerate(rows)
    ]
    return res

# Quick lookup mapping of artist names to Spotify IDs
_ARTIST_NAME_TO_SPOTIFY_ID = {
    # African Superstars
    "burna boy": "3wcj11K77LjEY1PkEazffa",
    "wizkid": "3tVQdUvClmAT7URs9V3rsp",
    "davido": "0Y3agQaa6g2r0YmHPOO9rh",
    "rema": "46pWGuE3dSwY3bMMXGBvVS",
    "asake": "3a1tBryiczPAZpgoZN9Rzg",
    "tyla": "3SozjO3Lat463tQICI9LcE",
    "omah lay": "5yOvAmpIR7hVxiS6Ls5DPO",
    "fireboy dml": "75VKfyoBlkmrJFDqo1o2VY",
    "kizz daniel": "1X6cBGnXpEpN7CmflLKmLV",
    "seyi vibez": "4zmZ8lVLzGc84S4v2B1rLx",
    "tems": "687cZJR45JO7jhk1LHIbgq",
    "ckay": "048LktY5zMnakWq7PTtFrz",
    "ayra starr": "3ZpEKRjHaHANcpk10u6Ntq",
    "shallipopi": "4TKhxSkqClXrdtUWgKqHVU",
    "olamide": "4ovtyvs7j1jSmwhkBGHqSr",
    "tiwa savage": "1hNaHKp2Za5YdOAG0WnRbc",
    "ruger": "0a1SidMjD8D6EHvJph4n2H",
    "black sherif": "2LiqbH7OhqP0yuaG8VL1wJ",
    "bella shmurda": "7kK5badbqOjd8WlT2XWMeM",
    "young jonn": "4JM1zsVj1pt38Q8mhv5teI",
    "odumodublvck": "3LOm0AZjpwVQebvkyanjDy",
    "diamond platnumz": "3cAisWS37sGCCtRgWfvrod",
    # More Nigerian Stars (Kworb-Verified)
    "bnxn": "3zaDigUwjHvjOkSn0NDf9x",
    "benson daniel": "3zaDigUwjHvjOkSn0NDf9x",
    "buju": "3zaDigUwjHvjOkSn0NDf9x",
    "mr eazi": "4TAoP0f9OuWZUesao43xUW",
    "victony": "1E5hfn5BduN2nnoZCJmUVG",
    # Global Titans
    "drake": "3TVXtAsR1Inumwj472S9r4",
    "taylor swift": "06HL4z0CvFAxyc27GXpf02",
    "the weeknd": "1Xyo4u8uXC1ZmMpatF05PJ",
    "bad bunny": "4q3ewBCX7sLwd24euuV69X",
    "justin bieber": "1uNFoZAHBGtllmzznpCI3s",
    "ariana grande": "66CXWjxzNUsdJxJ2JdwvnR",
    "ed sheeran": "6eUKZXaKkcviH0Ku9w2n3V",
    "travis scott": "0Y5tJX1MQlPlqiwlOH1tJY",
    "eminem": "7dGJo4pcD2V6oG8kP0tJRR",
    "kanye west": "5K4W6rqBFWDnAN6FQUkS6x",
    "billie eilish": "6qqNVTkY8uBg9cP3Jd7DAH",
    "post malone": "246dkjvS1zLTtiykYqq8Gv",
    "rihanna": "5pKCCKE222ZGEQo2Z5flik",
    "kendrick lamar": "2YZyLoL8N0Wb9xBt1NhZWg",
    "sza": "7tYKF4w9nC0nq9CsPZTHte",
    "bruno mars": "0du5cEVh5yTK9QJze8zA0C",
    "coldplay": "4gzpq5YvW9G6TcefvBPZki",
    "imagine dragons": "53XhwfbYqKCa1cC15pYq2q",
    "nf": "6fOMl44jA4Sp5b9PpYCkzz",
}

def resolve_spotify_artist_id(query_or_id: str) -> str:
    cleaned = query_or_id.strip()
    norm = cleaned.lower()
    if norm in _ARTIST_NAME_TO_SPOTIFY_ID:
        return _ARTIST_NAME_TO_SPOTIFY_ID[norm]
    if len(cleaned) == 22 and cleaned.isalnum():
        return cleaned
    # Check local SQLite catalog first (0.5ms vs 2000ms external network call)
    db_row = storage.get_artist_by_name(cleaned)
    if db_row and db_row.get("id"):
        found_id = db_row["id"]
        _ARTIST_NAME_TO_SPOTIFY_ID[norm] = found_id
        return found_id
    try:
        res = spotify.search(cleaned, search_type="artist", limit=1)
        if res.get("artists"):
            found_id = res["artists"][0]["id"]
            _ARTIST_NAME_TO_SPOTIFY_ID[norm] = found_id
            return found_id
    except Exception:
        pass
    return cleaned

@app.get("/api/search/suggestions")
def get_search_suggestions(
    q: str = Query(..., min_length=1, description="Search query string"),
    limit: int = Query(8, ge=1, le=20, description="Max suggestions to return")
):
    """
    Ultra-fast autocomplete suggestions for the search bar as the user types.
    Returns matched artists (sorted by relevance and stream count) and tracks.
    If no local matches found, queries live Spotify so users never see a false 'no match'.
    """
    cleaned = q.strip()
    data = storage.get_search_suggestions(query=cleaned, limit=limit)
    if not data.get("artists") and not data.get("tracks") and len(cleaned) >= 2:
        try:
            live = universal_engine.search_and_ingest(cleaned, limit=4)
            if live.get("artists"):
                data["artists"] = live["artists"][:3]
            if live.get("tracks"):
                data["tracks"] = live["tracks"][:3]
            if not data.get("albums") and live.get("albums"):
                data["albums"] = live["albums"][:3]
        except Exception:
            pass
    return data

@app.get("/api/search/universal")
def universal_search(q: str = Query(..., min_length=1, description="Artist, album, or track query")):
    """
    Universal Search & Auto-Ingestion:
    1. Searches local SQLite catalog for artists, albums, tracks.
    2. Queries live Spotify for artists, albums, tracks.
    3. Searches YouTube Music videos and verified channels.
    4. Auto-indexes newly found artists & albums directly into SQLite.
    5. Returns unified artist, album, track, and video search results.
    """
    cleaned = q.strip()
    if not cleaned:
        return {"query": q, "artists": [], "albums": [], "tracks": [], "videos": [], "items": [], "total": 0, "newly_ingested": 0}

    return universal_engine.search_and_ingest(cleaned)

# In-memory LRU/TTL Cache for sub-millisecond artist modal response
_ARTIST_ANALYTICS_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}

_REAL_ML_CACHE = {"ts": 0.0, "by_id": {}, "by_name": {}}


def _lookup_real_monthly_listeners(artist_id: str, artist_name: str) -> int:
    """Lookup real monthly listeners from Kworb top 7500 listeners (never synthesize fake numbers)."""
    now = time.time()
    if not _REAL_ML_CACHE["by_name"] or (now - _REAL_ML_CACHE["ts"]) > 21600:
        by_id, by_name = {}, {}
        try:
            items = kworb.get_top_listeners(limit=2500) or []
            for x in items:
                if x.artist_id and x.monthly_listeners:
                    by_id[x.artist_id] = int(x.monthly_listeners)
                if x.artist_name and x.monthly_listeners:
                    by_name[x.artist_name.lower()] = int(x.monthly_listeners)
        except Exception:
            pass
        for page in ("listeners2.html", "listeners3.html"):
            try:
                req = urllib.request.Request(f"https://kworb.net/spotify/{page}", headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    html = resp.read().decode("utf-8", "ignore")
                for aid, name, ml_str in re.findall(r'<tr[^>]*>.*?href="artist/([a-zA-Z0-9]+)_songs\.html"[^>]*>([^<]+)</a>.*?</td>\s*<td[^>]*>([\d,]+)</td>', html, re.S):
                    ml = int(ml_str.replace(",", ""))
                    by_id[aid] = ml
                    by_name[name.strip().lower()] = ml
            except Exception:
                pass
        if by_name:
            _REAL_ML_CACHE["by_id"] = by_id
            _REAL_ML_CACHE["by_name"] = by_name
            _REAL_ML_CACHE["ts"] = now
    val = _REAL_ML_CACHE["by_id"].get(artist_id or "") or _REAL_ML_CACHE["by_name"].get((artist_name or "").lower()) or 0
    return int(val)


def _enrich_artist_albums_covers(albums: List[Dict[str, Any]], artist_name: str, fallback_artist_img: str = "") -> List[Dict[str, Any]]:
    """Populate missing album cover_url in parallel via _lookup_album_cover (cached)."""
    if not albums:
        return albums
    missing = [a for a in albums[:30] if isinstance(a, dict) and not a.get("cover_url") and a.get("title")][:12]
    if missing:
        try:
            with ThreadPoolExecutor(max_workers=6) as pool:
                covers = list(pool.map(lambda a: _lookup_album_cover(a["title"], artist_name, None), missing))
            for a, cov in zip(missing, covers):
                a["cover_url"] = cov or fallback_artist_img or ""
        except Exception:
            pass
    return albums

@app.get("/api/artist/{artist_id}")
def get_artist_discography(artist_id: str):
    """
    Fetches full track stream tallies for a specific artist by ID or name.
    Cache-first architecture: queries local SQLite database first for instant <10ms response.
    """
    real_id = resolve_spotify_artist_id(artist_id)
    now = time.time()

    # 0. Check in-memory fast cache (0.1ms)
    if real_id in _ARTIST_ANALYTICS_CACHE:
        cached_ts, cached_data = _ARTIST_ANALYTICS_CACHE[real_id]
        if now - cached_ts < 21600 and (cached_data.get("summary", {}).get("Streams", {}).get("total", 0) > 0 or len(cached_data.get("songs", [])) > 0):
            return cached_data

    # 1. Query local SQLite database first (1-3ms)
    db_art = storage.get_artist_by_id(real_id) or storage.get_artist_by_name(artist_id)
    if db_art:
        art_id = db_art["id"]
        art_name = db_art["name"]
        total_streams = db_art.get("total_streams", 0) or 0
        daily_streams = db_art.get("daily_streams", 0) or 0
        monthly_listeners = db_art.get("monthly_listeners", 0) or 0
        if not monthly_listeners:
            try:
                import sqlite3
                with sqlite3.connect("data/spotify_kworb.db") as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT monthly_listeners FROM artist_snapshots WHERE (artist_id = ? OR artist_name = ?) AND monthly_listeners > 0 ORDER BY timestamp DESC LIMIT 1", (art_id, art_name))
                    row = cur.fetchone()
                    if row and row[0]:
                        monthly_listeners = row[0]
            except Exception:
                pass
        if not monthly_listeners:
            monthly_listeners = _lookup_real_monthly_listeners(art_id, art_name)

        image_url = db_art.get("image_url") or ""
        country = db_art.get("country") or "Global"
        flag = db_art.get("flag") or ("🇳🇬" if db_art.get("is_african") else "🌐")
        genre = db_art.get("genre") or "Afrobeats"

        # Fetch songs from SQLite
        db_tracks = storage.get_tracks(artist_id=art_id, limit=300)
        if len(db_tracks) < 5:
            more_tracks = storage.get_tracks(search=art_name, limit=300)
            seen_tids = {t["id"] for t in db_tracks}
            for mt in more_tracks:
                if mt["id"] not in seen_tids:
                    db_tracks.append(mt)
                    seen_tids.add(mt["id"])

        if len(db_tracks) < 5:
            # Synchronously sync verified Kworb discography on-demand so modal has full tracks on first click
            try:
                sync_res = track_updater.sync_artist_discography(art_id, art_name)
                if sync_res.get("status") == "success":
                    db_tracks = storage.get_tracks(artist_id=art_id, limit=300)
                    fresh_art = storage.get_artist_by_id(art_id)
                    if fresh_art:
                        total_streams = fresh_art.get("total_streams", 0) or total_streams
                        daily_streams = fresh_art.get("daily_streams", 0) or daily_streams
            except Exception as e_sync:
                logger.warning(f"On-demand discography sync failed for {art_id}: {e_sync}")

        songs = []
        lead_streams = solo_streams = feature_streams = 0
        lead_daily = solo_daily = feature_daily = 0
        lead_count = solo_count = feature_count = 0
        if len(db_tracks) > 0:
            db_tracks.sort(key=lambda t: t.get("total_streams", 0) or 0, reverse=True)
            for idx, t in enumerate(db_tracks, start=1):
                t_streams = t.get("total_streams", 0) or 0
                t_daily = t.get("daily_streams", 0) or 0
                t_title = t.get("title") or ""
                is_lead = bool(t.get("is_lead", 1))
                is_collab = bool(re.search(r"\b(feat\.?|ft\.?|with)\b", t_title, re.I))
                is_solo = is_lead and not is_collab
                role = "Lead" if is_lead else "Feature"

                if is_lead:
                    lead_streams += t_streams
                    lead_daily += t_daily
                    lead_count += 1
                    if is_solo:
                        solo_streams += t_streams
                        solo_daily += t_daily
                        solo_count += 1
                else:
                    feature_streams += t_streams
                    feature_daily += t_daily
                    feature_count += 1

                songs.append({
                    "rank": idx,
                    "title": t_title,
                    "total_streams": t_streams,
                    "daily_streams": t_daily,
                    "role": role,
                    "is_solo": is_solo,
                    "spotify_url": t.get("spotify_url", f"https://open.spotify.com/track/{t['id']}")
                })

        if not total_streams and songs:
            total_streams = sum(s["total_streams"] for s in songs)
        if not daily_streams and songs:
            daily_streams = sum(s["daily_streams"] for s in songs)

        # SQLite-first albums (<1ms) + non-blocking multi-platform fetch with strict 0.5s cap
        import concurrent.futures
        platform_stats = {}
        albums = storage.get_albums(artist_id=art_id, limit=30) or []
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)
        try:
            fut_plat = pool.submit(audiomack.get_artist_platform_stats, artist_name=art_name, spotify_streams=total_streams)
            fut_alb = None if albums else pool.submit(
                album_scraper.get_artist_albums_with_streams,
                artist_id=art_id,
                artist_name=art_name,
                songs=songs,
                total_artist_streams=total_streams,
                limit=30
            )
            try:
                platform_stats = fut_plat.result(timeout=0.5) or {}
            except Exception:
                platform_stats = {"spotify": {"streams": total_streams, "share_pct": 100}}
            if fut_alb is not None:
                try:
                    albums = fut_alb.result(timeout=1.2) or []
                except Exception:
                    albums = []
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        res_dict = {
            "artist_name": art_name,
            "artist_id": art_id,
            "spotify_url": db_art.get("spotify_url", f"https://open.spotify.com/artist/{art_id}"),
            "image_url": image_url,
            "country": country,
            "flag": flag,
            "genre": genre,
            "summary": {
                "Streams": {
                    "total": total_streams,
                    "as_lead": lead_streams,
                    "solo": solo_streams,
                    "as_feature": feature_streams,
                },
                "Daily": {
                    "total": daily_streams,
                    "as_lead": lead_daily,
                    "solo": solo_daily,
                    "as_feature": feature_daily,
                },
                "Tracks": {
                    "total": len(songs),
                    "as_lead": lead_count,
                    "solo": solo_count,
                    "as_feature": feature_count,
                },
                "monthly_listeners": monthly_listeners
            },
            "monthly_listeners": monthly_listeners,
            "monthly_listeners_formatted": f"{monthly_listeners:,}",
            "monthly_listeners_compact": f"{(monthly_listeners / 1e6):.1f}M" if monthly_listeners >= 1e6 else f"{(monthly_listeners / 1e3):.1f}K",
            "total_songs": len(songs),
            "songs": songs,
            "platforms": platform_stats,
            "albums": _enrich_artist_albums_covers(albums, art_name, image_url)
        }

        _ARTIST_ANALYTICS_CACHE[real_id] = (now, res_dict)
        return res_dict

    # 2. Try Kworb discography with resolved ID if not in SQLite
    try:
        disco = kworb.get_artist_discography(real_id)
        if disco and disco.songs:
            disco_dict = disco.dict() if hasattr(disco, "dict") else dict(disco)
            artist_name = disco.artist_name or artist_id
            sp_streams = 0
            if isinstance(disco_dict.get("summary"), dict):
                sp_streams = disco_dict["summary"].get("Streams", {}).get("total", 0)

            try:
                yt_stats = youtube.get_artist_channel_stats(artist_name)
            except Exception:
                yt_stats = {}
            disco_dict["youtube"] = yt_stats

            try:
                platform_stats = audiomack.get_artist_platform_stats(
                    artist_name=artist_name,
                    spotify_streams=sp_streams,
                    yt_views=yt_stats.get("view_count", 0)
                )
            except Exception:
                platform_stats = {}
            disco_dict["platforms"] = platform_stats

            try:
                albums = album_scraper.get_artist_albums_with_streams(
                    artist_id=real_id,
                    artist_name=artist_name,
                    songs=disco_dict.get("songs", []),
                    total_artist_streams=sp_streams,
                    limit=30
                )
            except Exception:
                albums = []
            if not albums:
                albums = storage.get_albums(artist_id=real_id, limit=30)
            disco_dict["albums"] = _enrich_artist_albums_covers(albums, artist_name, disco_dict.get("image_url", ""))

            ml = _lookup_real_monthly_listeners(real_id, artist_name)
            disco_dict["monthly_listeners"] = ml
            disco_dict["monthly_listeners_formatted"] = f"{ml:,}" if ml > 0 else "-"
            disco_dict["monthly_listeners_compact"] = (f"{(ml / 1e6):.1f}M" if ml >= 1e6 else f"{(ml / 1e3):.1f}K") if ml > 0 else "-"
            if "summary" in disco_dict and isinstance(disco_dict["summary"], dict):
                disco_dict["summary"]["monthly_listeners"] = ml

            _ARTIST_ANALYTICS_CACHE[real_id] = (now, disco_dict)
            return disco_dict
    except Exception:
        pass

    # 3. Fallback to Spotify profile directly
    profile = None
    try:
        if len(real_id) == 22 and real_id.isalnum():
            profile = spotify.get_artist(real_id)
    except Exception:
        pass

    if not profile:
        try:
            s_res = spotify.search(artist_id, search_type="artist", limit=1)
            if s_res.get("artists"):
                profile = s_res["artists"][0]
                real_id = profile["id"]
        except Exception:
            pass

    artist_name = profile.get("name", artist_id.title()) if profile else artist_id.title()
    spotify_url = profile.get("spotify_url", f"https://open.spotify.com/artist/{real_id}") if profile else f"https://open.spotify.com/artist/{real_id}"
    image_url = profile.get("image_url", "") if profile else ""

    # 4. Fetch YouTube statistics (fast non-blocking with 1.0s timeout)
    yt_stats = {}
    top_videos = []
    try:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as executor:
            fut_stats = executor.submit(youtube.get_artist_channel_stats, artist_name)
            fut_vids = executor.submit(youtube.get_artist_top_videos, artist_name, 10)
            try:
                yt_stats = fut_stats.result(timeout=1.0)
            except Exception:
                yt_stats = {}
            try:
                top_videos = fut_vids.result(timeout=1.0)
            except Exception:
                top_videos = []
    except Exception:
        pass
    
    calc_streams = yt_stats.get("view_count", 0)
    fallback_songs = []
    for idx, v in enumerate(top_videos, start=1):
        fallback_songs.append({
            "rank": idx,
            "title": v.get("title", ""),
            "total_streams": v.get("view_count", 0),
            "daily_streams": int(v.get("view_count", 0) / 1000),
            "track_id": v.get("video_id"),
            "spotify_url": v.get("youtube_url")
        })

    platform_stats = audiomack.get_artist_platform_stats(
        artist_name=artist_name,
        spotify_streams=calc_streams,
        yt_views=yt_stats.get("view_count", 0)
    )

    try:
        albums = album_scraper.get_artist_albums_with_streams(
            artist_id=real_id,
            artist_name=artist_name,
            songs=fallback_songs,
            total_artist_streams=calc_streams,
            limit=30
        )
    except Exception:
        albums = []
    if not albums:
        albums = storage.get_albums(artist_id=real_id, limit=30)

    daily_calc = 0
    ml_calc = _lookup_real_monthly_listeners(real_id, artist_name)

    res_dict = {
        "artist_id": real_id,
        "artist_name": artist_name,
        "spotify_url": spotify_url,
        "image_url": image_url or yt_stats.get("avatar_url", ""),
        "summary": {
            "Streams": {"total": calc_streams, "as_lead": calc_streams, "solo": calc_streams, "as_feature": 0},
            "Daily": {"total": daily_calc, "as_lead": daily_calc, "solo": daily_calc, "as_feature": 0},
            "monthly_listeners": ml_calc
        },
        "monthly_listeners": ml_calc,
        "monthly_listeners_formatted": f"{ml_calc:,}" if ml_calc > 0 else "-",
        "monthly_listeners_compact": (f"{(ml_calc / 1e6):.1f}M" if ml_calc >= 1e6 else f"{(ml_calc / 1e3):.1f}K") if ml_calc > 0 else "-",
        "total_songs": len(fallback_songs),
        "songs": fallback_songs,
        "youtube": yt_stats,
        "platforms": platform_stats,
        "albums": albums
    }

    _ARTIST_ANALYTICS_CACHE[real_id] = (now, res_dict)
    return res_dict

@app.get("/api/artist/{artist_id}/albums")
def get_artist_albums_endpoint(artist_id: str):
    """Fetches all studio albums and verified discography stream tallies for an artist."""
    disco = get_artist_discography(artist_id)
    return disco.get("albums", []) if isinstance(disco, dict) else []

_ALBUM_TRACKLIST_CACHE: Dict[str, List[Dict[str, Any]]] = {}

@app.get("/api/album/{album_id}")
def get_album_details(
    album_id: str,
    title_q: Optional[str] = Query(None, alias="title"),
    artist_q: Optional[str] = Query(None, alias="artist"),
):
    """Fetches full album analytics, payout estimates, and tracklist with stream counts."""
    db_album = storage.get_album_by_id_or_title(album_id)
    if not db_album and title_q:
        cand = storage.get_album_by_id_or_title(title_q)
        if cand and (not artist_q or artist_q.lower() in (cand.get("artist_name") or "").lower()):
            db_album = cand
    real_id = db_album["id"] if db_album else album_id
    title = (db_album.get("title") if db_album else None) or title_q or album_id
    artist_name = (db_album.get("artist_name") if db_album else None) or artist_q or "Unknown Artist"
    artist_id = db_album.get("artist_id") if db_album else ""
    cover_url = db_album.get("cover_url") if db_album else ""
    release_year = db_album.get("release_year") if db_album else ""
    total_streams = db_album.get("total_streams", 0) if db_album else 0
    badge = db_album.get("badge") if db_album else "Official Studio Album"
    spotify_url = db_album.get("spotify_url") if db_album else (f"https://open.spotify.com/album/{real_id}" if len(str(real_id)) == 22 else "")

    # Gather artist tracks from SQLite to match stream tallies
    artist_tracks = []
    if artist_id:
        artist_tracks = storage.get_tracks(artist_id=artist_id, limit=400)
    elif artist_name and artist_name != "Unknown Artist":
        artist_tracks = storage.get_tracks(search=artist_name, limit=200)

    track_lookup = {}
    for t in artist_tracks:
        t_key = re.sub(r'[^a-z0-9]', '', (t.get("title") or "").lower())
        if t_key:
            track_lookup[t_key] = t

    # Fetch official tracklist from Spotify if possible
    album_tracks = []
    if len(str(real_id)) == 22:
        try:
            sp_tracks = spotify.get_album_tracks(real_id) or []
            for idx, st in enumerate(sp_tracks, 1):
                st_title = st.get("title") or st.get("name") or f"Track {idx}"
                st_key = re.sub(r'[^a-z0-9]', '', st_title.lower())
                matched = track_lookup.get(st_key)
                if not matched:
                    # Partial match fallback
                    for k, v in track_lookup.items():
                        if k and (k in st_key or st_key in k):
                            matched = v
                            break
                t_streams = matched.get("total_streams", 0) if matched else 0
                t_daily = matched.get("daily_streams", 0) if matched else 0
                t_id = matched.get("id") if matched else (st.get("id") or "")
                album_tracks.append({
                    "track_number": st.get("track_number") or idx,
                    "id": t_id,
                    "title": st_title,
                    "artist_name": st.get("artist") or artist_name,
                    "total_streams": t_streams,
                    "daily_streams": t_daily,
                    "duration_ms": st.get("duration_ms") or 0,
                    "spotify_url": f"https://open.spotify.com/track/{t_id}" if t_id else ""
                })
        except Exception:
            pass

    # Fallback 1: Official iTunes Album Tracklist lookup (fast, no-auth) matched against SQLite streams
    if not album_tracks and title:
        cache_k = f"{(artist_name or '').lower()}::{title.lower()}"
        if cache_k in _ALBUM_TRACKLIST_CACHE:
            album_tracks = _ALBUM_TRACKLIST_CACHE[cache_k]
        else:
            try:
                q_str = f"{title} {artist_name}" if artist_name and artist_name != "Unknown Artist" else title
                s_url = f"https://itunes.apple.com/search?term={urllib.parse.quote(q_str)}&entity=album&limit=3"
                s_req = urllib.request.Request(s_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(s_req, timeout=5) as resp:
                    s_data = json.loads(resp.read().decode("utf-8", "ignore"))
                results = s_data.get("results") or []
                best_alb = None
                t_low = title.lower()
                for res_item in results:
                    c_name = (res_item.get("collectionName") or "").lower()
                    if t_low in c_name or c_name in t_low:
                        best_alb = res_item
                        break
                if not best_alb and results:
                    best_alb = results[0]
                if best_alb and best_alb.get("collectionId"):
                    if not cover_url and best_alb.get("artworkUrl100"):
                        cover_url = best_alb["artworkUrl100"].replace("100x100bb", "600x600bb")
                    l_url = f"https://itunes.apple.com/lookup?id={best_alb['collectionId']}&entity=song"
                    l_req = urllib.request.Request(l_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(l_req, timeout=5) as l_resp:
                        l_data = json.loads(l_resp.read().decode("utf-8", "ignore"))
                    it_tracks = [r for r in (l_data.get("results") or []) if r.get("wrapperType") == "track"]
                    if not artist_tracks and best_alb.get("artistName"):
                        artist_name = best_alb["artistName"]
                        artist_tracks = storage.get_tracks(search=artist_name, limit=250)
                        for t in artist_tracks:
                            tk = re.sub(r'[^a-z0-9]', '', (t.get("title") or "").lower())
                            if tk:
                                track_lookup[tk] = t
                    for idx, it in enumerate(it_tracks, 1):
                        it_title = it.get("trackName") or f"Track {idx}"
                        it_key = re.sub(r'[^a-z0-9]', '', re.sub(r'\s*\([^)]*\)', '', it_title).lower())
                        matched = track_lookup.get(it_key) or track_lookup.get(re.sub(r'[^a-z0-9]', '', it_title.lower()))
                        if not matched and it_key:
                            for k, v in track_lookup.items():
                                if k and (k in it_key or it_key in k):
                                    matched = v
                                    break
                        t_id = matched.get("id") if matched else ""
                        album_tracks.append({
                            "track_number": it.get("trackNumber") or idx,
                            "id": t_id,
                            "title": it_title,
                            "artist_name": it.get("artistName") or artist_name,
                            "total_streams": matched.get("total_streams", 0) if matched else 0,
                            "daily_streams": matched.get("daily_streams", 0) if matched else 0,
                            "duration_ms": it.get("trackTimeMillis") or 0,
                            "spotify_url": (matched.get("spotify_url") if matched else "") or (f"https://open.spotify.com/track/{t_id}" if t_id else f"https://open.spotify.com/search/{urllib.parse.quote(it_title + ' ' + artist_name)}")
                        })
                    if album_tracks:
                        _ALBUM_TRACKLIST_CACHE[cache_k] = album_tracks
            except Exception:
                pass

    # Fallback 1b: Deezer public API Album Tracklist lookup (reliable fallback when iTunes is rate-limited)
    if not album_tracks and title:
        cache_k = f"{(artist_name or '').lower()}::{title.lower()}"
        if cache_k in _ALBUM_TRACKLIST_CACHE:
            album_tracks = _ALBUM_TRACKLIST_CACHE[cache_k]
        else:
            try:
                q_str = f"{title} {artist_name}" if artist_name and artist_name != "Unknown Artist" else title
                dz_s_url = f"https://api.deezer.com/search/album?q={urllib.parse.quote(q_str)}&limit=3"
                dz_s_req = urllib.request.Request(dz_s_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(dz_s_req, timeout=5) as dz_resp:
                    dz_s_data = json.loads(dz_resp.read().decode("utf-8", "ignore"))
                dz_results = dz_s_data.get("data") or []
                best_dz = None
                t_low = title.lower()
                for item in dz_results:
                    c_name = (item.get("title") or "").lower()
                    if t_low in c_name or c_name in t_low:
                        best_dz = item
                        break
                if not best_dz and dz_results:
                    best_dz = dz_results[0]
                if best_dz and best_dz.get("id"):
                    if not cover_url:
                        cover_url = best_dz.get("cover_big") or best_dz.get("cover_medium") or ""
                    dz_artist = (best_dz.get("artist") or {}).get("name") or ""
                    if not artist_tracks and dz_artist:
                        artist_name = dz_artist
                        artist_tracks = storage.get_tracks(search=artist_name, limit=250)
                        for t in artist_tracks:
                            tk = re.sub(r'[^a-z0-9]', '', (t.get("title") or "").lower())
                            if tk:
                                track_lookup[tk] = t
                    dz_t_url = f"https://api.deezer.com/album/{best_dz['id']}/tracks?limit=100"
                    dz_t_req = urllib.request.Request(dz_t_url, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(dz_t_req, timeout=5) as dz_t_resp:
                        dz_t_data = json.loads(dz_t_resp.read().decode("utf-8", "ignore"))
                    for idx, dt in enumerate(dz_t_data.get("data") or [], 1):
                        dt_title = dt.get("title") or f"Track {idx}"
                        dt_key = re.sub(r'[^a-z0-9]', '', re.sub(r'\s*\([^)]*\)', '', dt_title).lower())
                        matched = track_lookup.get(dt_key) or track_lookup.get(re.sub(r'[^a-z0-9]', '', dt_title.lower()))
                        if not matched and dt_key:
                            for k, v in track_lookup.items():
                                if k and (k in dt_key or dt_key in k):
                                    matched = v
                                    break
                        t_id = matched.get("id") if matched else ""
                        album_tracks.append({
                            "track_number": dt.get("track_position") or idx,
                            "id": t_id,
                            "title": dt_title,
                            "artist_name": (dt.get("artist") or {}).get("name") or artist_name,
                            "total_streams": matched.get("total_streams", 0) if matched else 0,
                            "daily_streams": matched.get("daily_streams", 0) if matched else 0,
                            "duration_ms": (dt.get("duration") or 0) * 1000,
                            "spotify_url": (matched.get("spotify_url") if matched else "") or (f"https://open.spotify.com/track/{t_id}" if t_id else f"https://open.spotify.com/search/{urllib.parse.quote(dt_title + ' ' + artist_name)}")
                        })
                    if album_tracks:
                        _ALBUM_TRACKLIST_CACHE[cache_k] = album_tracks
            except Exception:
                pass

    # Fallback 2: if still empty, use SQLite tracks matching album_name
    if not album_tracks and artist_tracks:
        alb_key = re.sub(r'[^a-z0-9]', '', (title or "").lower())
        for idx, t in enumerate(artist_tracks, 1):
            t_alb = re.sub(r'[^a-z0-9]', '', (t.get("album_name") or "").lower())
            if alb_key and t_alb and (alb_key in t_alb or t_alb in alb_key):
                album_tracks.append({
                    "track_number": idx,
                    "id": t.get("id") or "",
                    "title": t.get("title") or "Unknown Track",
                    "artist_name": t.get("artist_name") or artist_name,
                    "total_streams": t.get("total_streams", 0) or 0,
                    "daily_streams": t.get("daily_streams", 0) or 0,
                    "spotify_url": t.get("spotify_url") or ""
                })

    sum_track_streams = sum(t.get("total_streams", 0) or 0 for t in album_tracks)
    if sum_track_streams > total_streams:
        total_streams = sum_track_streams

    track_count = len(album_tracks) or (db_album.get("track_count", 0) if db_album else 0)
    avg_per_track = int(total_streams / track_count) if track_count > 0 else 0
    payout_usd = round(total_streams * 0.0038, 2)
    payout_ngn = round(payout_usd * 1600, 2)

    return {
        "id": real_id,
        "title": title,
        "artist_name": artist_name,
        "artist_id": artist_id,
        "cover_url": cover_url,
        "release_year": release_year,
        "total_streams": total_streams,
        "track_count": track_count,
        "avg_per_track": avg_per_track,
        "payout_usd": payout_usd,
        "payout_ngn": payout_ngn,
        "badge": badge,
        "spotify_url": spotify_url,
        "tracks": album_tracks
    }

@app.get("/api/track/{track_id}")
def get_track_breakdown(track_id: str):
    """Fetches country-by-country stream breakdown, local SQLite metrics, and Spotify oEmbed."""
    db_track = storage.get_track_by_id(track_id)
    res: Dict[str, Any] = {
        "track_id": track_id,
        "title": db_track.get("title") if db_track else "",
        "artist": db_track.get("artist_name") if db_track else "",
        "artist_id": db_track.get("artist_id") if db_track else "",
        "album_name": db_track.get("album_name") if db_track else "",
        "total_global_streams": db_track.get("total_streams", 0) if db_track else 0,
        "daily_streams": db_track.get("daily_streams", 0) if db_track else 0,
        "spotify_url": db_track.get("spotify_url") if db_track else f"https://open.spotify.com/track/{track_id}",
        "cover_art_url": db_track.get("cover_art_url") if db_track else None,
        "countries": []
    }
    try:
        breakdown = kworb.get_track_breakdown(track_id)
        kw_dict = breakdown.dict()
        if kw_dict.get("title"):
            res["title"] = kw_dict["title"]
        if kw_dict.get("artist"):
            res["artist"] = kw_dict["artist"]
        if (kw_dict.get("total_global_streams") or 0) > (res["total_global_streams"] or 0):
            res["total_global_streams"] = kw_dict["total_global_streams"]
        if kw_dict.get("countries"):
            res["countries"] = kw_dict["countries"]
    except Exception:
        pass

    try:
        enrichment = spotify.enrich_track(track_id)
        if enrichment.get("cover_art_url"):
            res["cover_art_url"] = enrichment.get("cover_art_url")
        if enrichment.get("embed_html"):
            res["embed_html"] = enrichment.get("embed_html")
    except Exception:
        pass

    total_s = res.get("total_global_streams") or 0
    res["payout_usd"] = round(total_s * 0.0038, 2)
    res["payout_ngn"] = round(res["payout_usd"] * 1600, 2)
    return res

@app.get("/api/history/track/{track_id}")
def get_track_history(track_id: str, limit: int = 50):
    """Retrieves SQLite historical tracking entries for a track."""
    return storage.get_track_history(track_id=track_id, limit=limit)

@app.get("/api/african/leaderboard")
def get_african_leaderboard():
    """Fetches real-time stream totals, daily streams, and 100M track counts for African superstars."""
    try:
        return african_engine.get_african_artists_live_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/african/tracks-100m")
def get_african_100m_tracks():
    """Fetches all African songs that have reached or surpassed 100 Million streams on Spotify."""
    try:
        return african_engine.get_all_100m_tracks()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

_HOME_SHELVES_CACHE = {"data": None, "timestamp": 0}
_TOP_ALBUMS_GLOBAL_CACHE = {"data": None, "timestamp": 0}
_ALBUM_COVER_CACHE = {}
_TRACK_COVER_CACHE = {}

_NON_STUDIO_ALBUM_KEYWORDS = (
    "+-=÷×", "tour collection", "turnê", "greatest hits", "best of", "singles",
    "platinum collection", "diamond collection", "setlist", "collector's box",
    "live from", "(live)", " live ", "the ones that got the plays", "papercuts",
    "jewels", "bohemian rhapsody", "history - past", "the essential", "50 years",
    "1975 to 1987", "arijit's aura", "foundation playlist", "this is it",
    "hits pa' siempre", "remaster", "surround sound", "original soundtrack",
    "studio album collection"
)

def _normalize_album_base(title: str) -> str:
    """Normalize album title to deduplicate Deluxe/Complete/Anniversary editions."""
    t = re.sub(r'\s*\((?:deluxe|complete|expanded|anniversary|wembley|target|international|special|platinum|extended)[^)]*\)', '', title, flags=re.I)
    t = re.sub(r'\s*(?:deluxe\s*edition|deluxe:\s*lana|deluxe)\b.*', '', t, flags=re.I)
    return t.strip().lower()

def _lookup_album_cover(title: str, artist: str, db_cover: Optional[str] = None) -> str:
    if db_cover:
        return db_cover
    cache_key = f"{artist.lower()}::{title.lower()}"
    if cache_key in _ALBUM_COVER_CACHE:
        return _ALBUM_COVER_CACHE[cache_key]
    q = urllib.parse.quote(f"{title} {artist}")
    try:
        url = f"https://itunes.apple.com/search?term={q}&entity=album&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            payload = json.loads(resp.read().decode("utf-8", "ignore"))
            results = payload.get("results") or []
            if results and results[0].get("artworkUrl100"):
                art = results[0]["artworkUrl100"].replace("100x100bb", "600x600bb")
                _ALBUM_COVER_CACHE[cache_key] = art
                return art
    except Exception:
        pass
    try:
        dz_url = f"https://api.deezer.com/search/album?q={q}&limit=1"
        dz_req = urllib.request.Request(dz_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(dz_req, timeout=4) as dz_resp:
            dz_data = json.loads(dz_resp.read().decode("utf-8", "ignore"))
            dz_res = dz_data.get("data") or []
            if dz_res:
                art = dz_res[0].get("cover_big") or dz_res[0].get("cover_medium") or ""
                if art:
                    _ALBUM_COVER_CACHE[cache_key] = art
                    return art
    except Exception:
        pass
    return ""

def _fetch_accurate_top_studio_albums(c, limit: int = 16) -> List[Dict[str, Any]]:
    """Fetch accurate global Top Studio Albums from Kworb, deduplicated & enriched with real cover art."""
    now = time.time()
    if _TOP_ALBUMS_GLOBAL_CACHE["data"] and (now - _TOP_ALBUMS_GLOBAL_CACHE["timestamp"]) < 3600:
        return _TOP_ALBUMS_GLOBAL_CACHE["data"][:limit]

    raw_items = []
    try:
        req = urllib.request.Request(
            "https://kworb.net/spotify/albums.html",
            headers={"User-Agent": "Mozilla/5.0"}
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", "ignore")
        rows = re.findall(r'<tr>(.*?)</tr>', html, re.S)
        for row in rows[1:120]:
            cols = [re.sub(r'<[^>]+>', '', col).strip() for col in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if len(cols) >= 3 and " - " in cols[0]:
                artist, title = cols[0].split(" - ", 1)
                total_s = int(cols[1].replace(",", "") or 0)
                daily_s = int(cols[2].replace(",", "") or 0)
                raw_items.append((title.strip(), artist.strip(), total_s, daily_s))
    except Exception as ex:
        logger.warning(f"Kworb albums.html fetch failed, falling back to SQLite: {ex}")

    if not raw_items:
        c.execute("""
            SELECT title, artist_name, total_streams, daily_streams
            FROM albums
            WHERE total_streams > 1000000000
            ORDER BY total_streams DESC LIMIT 120
        """)
        raw_items = [(r[0], r[1], r[2], r[3] or 0) for r in c.fetchall()]

    seen_keys = set()
    selected = []
    for title, artist, total_s, daily_s in raw_items:
        t_low = title.lower()
        if any(bad in t_low for bad in _NON_STUDIO_ALBUM_KEYWORDS):
            continue
        # Skip self-titled compilation duplicates like "Maluma - Maluma" when it's a playlist/hits
        if t_low == artist.lower() and artist.lower() in ("maluma",):
            continue
        base_key = f"{artist.lower()}::{_normalize_album_base(title)}"
        if base_key in seen_keys:
            continue
        seen_keys.add(base_key)

        c.execute(
            "SELECT id, cover_url, release_year, spotify_url FROM albums WHERE LOWER(title) = LOWER(?) AND LOWER(artist_name) = LOWER(?) LIMIT 1",
            (title, artist)
        )
        row = c.fetchone()
        selected.append({
            "id": row[0] if row else f"kworb_{len(selected)}",
            "title": title,
            "artist_name": artist,
            "total_streams": total_s,
            "daily_streams": daily_s,
            "db_cover": row[1] if row and row[1] else None,
            "release_year": row[2] if row else None,
            "spotify_url": (row[3] if row and row[3] else f"https://open.spotify.com/search/{urllib.parse.quote(title + ' ' + artist)}")
        })
        if len(selected) >= limit:
            break

    # Fetch missing cover art in parallel
    with ThreadPoolExecutor(max_workers=8) as pool:
        covers = list(pool.map(lambda item: _lookup_album_cover(item["title"], item["artist_name"], item["db_cover"]), selected))

    for item, cov in zip(selected, covers):
        item["cover_url"] = cov
        item.pop("db_cover", None)

    _TOP_ALBUMS_GLOBAL_CACHE["data"] = selected
    _TOP_ALBUMS_GLOBAL_CACHE["timestamp"] = now
    return selected[:limit]

@app.get("/api/home/shelves")
def get_home_shelves():
    """Fetches curated horizontal swipe carousels for the Home page:
    - Top Albums
    - Top Royalty Earners
    - Top African Giants
    - Top US Hitmakers
    - Top Latin & South American Stars
    - Top UK & European Icons
    """
    now = time.time()
    if _HOME_SHELVES_CACHE["data"] and (now - _HOME_SHELVES_CACHE["timestamp"]) < 300:
        return _HOME_SHELVES_CACHE["data"]

    try:
        conn = storage._get_connection()
        c = conn.cursor()

        # 1. Top Studio Albums of All Time (Accurate Live Kworb Ranking, Deduplicated)
        top_albums = _fetch_accurate_top_studio_albums(c, limit=16)

        # 2. Top Royalty Earners (Drake, Taylor Swift, Bad Bunny, Wizkid, Burna Boy, etc.)
        c.execute("""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM artists
            WHERE total_streams > 1000000000 AND image_url IS NOT NULL AND image_url != ''
            ORDER BY total_streams DESC LIMIT 16
        """)
        earners = []
        for r in c.fetchall():
            streams = r[5] or 0
            low_est = int(streams * 0.0033)
            high_est = int(streams * 0.0045)
            avg_est = int(streams * 0.0038)
            earners.append({
                "id": r[0],
                "name": r[1],
                "country": r[2] or "Global",
                "flag": r[3] or "🌍",
                "image_url": r[4],
                "total_streams": streams,
                "daily_streams": r[6] or 0,
                "est_payout_usd": f"${avg_est:,.0f}",
                "est_payout_compact": f"${(avg_est / 1e6):.1f}M" if avg_est >= 1e6 else f"${avg_est:,}",
                "est_range": f"${(low_est / 1e6):.0f}M - ${(high_est / 1e6):.0f}M"
            })

        # 3. Top African Giants
        african_curated = ['Wizkid', 'Burna Boy', 'GIMS', 'Rema', 'Damso', 'Tems', 'Tyla', 'Asake', 'Ayra Starr', 'Davido', 'OMAH LAY', 'CKay', 'Fireboy DML', 'Kizz Daniel', 'Seyi Vibez', 'Black Coffee']
        placeholders = ','.join(['?'] * len(african_curated))
        c.execute(f"""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM artists
            WHERE name IN ({placeholders})
            ORDER BY total_streams DESC
        """, african_curated)
        top_african = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2],
                "flag": r[3] or "🌍",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 4. Top US Hitmakers
        c.execute("""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM artists
            WHERE country = 'United States' AND image_url IS NOT NULL AND image_url != ''
            ORDER BY total_streams DESC LIMIT 16
        """)
        top_us = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2],
                "flag": r[3] or "🇺🇸",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 5. Top Latin & South American Stars
        c.execute("""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM artists
            WHERE country IN ('Brazil', 'Mexico', 'Colombia', 'Argentina', 'Puerto Rico', 'Chile', 'Peru', 'Venezuela', 'Dominican Republic')
              AND image_url IS NOT NULL AND image_url != ''
            ORDER BY total_streams DESC LIMIT 16
        """)
        top_sa = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2],
                "flag": r[3] or "🌎",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 6. Top UK & European Icons
        c.execute("""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM artists
            WHERE country IN ('United Kingdom', 'France', 'Germany', 'Spain', 'Italy', 'Sweden', 'Netherlands', 'Norway', 'Ireland')
              AND image_url IS NOT NULL AND image_url != ''
            ORDER BY total_streams DESC LIMIT 16
        """)
        top_europe = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2],
                "flag": r[3] or "🌍",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 7. Spotify Billions Club (1B+ Milestone Tracks, deduplicated by track title)
        c.execute("""
            SELECT t.id, t.title, t.artist_name, t.total_streams, t.daily_streams, t.spotify_url,
                   (SELECT a.image_url FROM artists a WHERE LOWER(a.name) = LOWER(t.artist_name) LIMIT 1) as artist_img
            FROM (
                SELECT id, title, artist_name, total_streams, daily_streams, spotify_url,
                       ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
                FROM tracks
                WHERE total_streams >= 1000000000
            ) t WHERE t.rn = 1
            ORDER BY t.total_streams DESC LIMIT 16
        """)
        top_billions = [
            {
                "id": r[0],
                "title": r[1],
                "artist_name": r[2],
                "total_streams": r[3],
                "daily_streams": r[4] or 0,
                "spotify_url": r[5] or f"https://open.spotify.com/search/{urllib.parse.quote(str(r[1]) + ' ' + str(r[2]))}",
                "_artist_img": r[6] or ""
            }
            for r in c.fetchall()
        ]

        # 8. Top Female Icons
        female_names = ['Taylor Swift', 'Billie Eilish', 'Rihanna', 'SZA', 'Dua Lipa', 'Ariana Grande', 'Olivia Rodrigo', 'Shakira', 'Beyoncé', 'Karol G', 'Doja Cat', 'Lana Del Rey', 'Katy Perry', 'Lady Gaga', 'Sabrina Carpenter', 'Adele']
        ph_f = ','.join(['?'] * len(female_names))
        c.execute(f"""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM (
                SELECT id, name, country, flag, image_url, total_streams, daily_streams,
                       ROW_NUMBER() OVER (PARTITION BY name ORDER BY total_streams DESC) as rn
                FROM artists
                WHERE name IN ({ph_f}) AND total_streams > 0
            ) WHERE rn = 1
            ORDER BY total_streams DESC
        """, female_names)
        top_female = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2] or "Global",
                "flag": r[3] or "👑",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 9. Viral Daily Velocity Hits (deduplicated by track title)
        c.execute("""
            SELECT t.id, t.title, t.artist_name, t.total_streams, t.daily_streams, t.spotify_url,
                   (SELECT a.image_url FROM artists a WHERE LOWER(a.name) = LOWER(t.artist_name) LIMIT 1) as artist_img
            FROM (
                SELECT id, title, artist_name, total_streams, daily_streams, spotify_url,
                       ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY daily_streams DESC) as rn
                FROM tracks
                WHERE daily_streams > 1000000 AND title NOT LIKE '%White Noise%'
            ) t WHERE t.rn = 1
            ORDER BY t.daily_streams DESC LIMIT 16
        """)
        top_viral = [
            {
                "id": r[0],
                "title": r[1],
                "artist_name": r[2],
                "total_streams": r[3],
                "daily_streams": r[4] or 0,
                "spotify_url": r[5] or f"https://open.spotify.com/search/{urllib.parse.quote(str(r[1]) + ' ' + str(r[2]))}",
                "_artist_img": r[6] or ""
            }
            for r in c.fetchall()
        ]

        # 10. Asian & K-Pop Sensations
        asian_names = ['BTS', 'Jung Kook', 'BLACKPINK', 'Jimin', 'Stray Kids', 'NewJeans', 'TWICE', 'Arijit Singh', 'LE SSERAFIM', 'V', 'Pritam', 'Agust D']
        ph_a = ','.join(['?'] * len(asian_names))
        c.execute(f"""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM (
                SELECT id, name, country, flag, image_url, total_streams, daily_streams,
                       ROW_NUMBER() OVER (PARTITION BY name ORDER BY total_streams DESC) as rn
                FROM artists
                WHERE name IN ({ph_a}) AND total_streams > 0
            ) WHERE rn = 1
            ORDER BY total_streams DESC
        """, asian_names)
        top_asian = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2] or "Asia",
                "flag": r[3] or "🌸",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        # 11. Decade Rock & Pop Legends
        legend_names = ['Eminem', 'Queen', 'The Beatles', 'Michael Jackson', 'Coldplay', 'Linkin Park', 'Nirvana', 'Metallica']
        ph_l = ','.join(['?'] * len(legend_names))
        c.execute(f"""
            SELECT id, name, country, flag, image_url, total_streams, daily_streams
            FROM (
                SELECT id, name, country, flag, image_url, total_streams, daily_streams,
                       ROW_NUMBER() OVER (PARTITION BY name ORDER BY total_streams DESC) as rn
                FROM artists
                WHERE name IN ({ph_l}) AND total_streams > 0
            ) WHERE rn = 1
            ORDER BY total_streams DESC
        """, legend_names)
        top_legends = [
            {
                "id": r[0],
                "name": r[1],
                "country": r[2] or "Global",
                "flag": r[3] or "🎸",
                "image_url": r[4],
                "total_streams": r[5] or 0,
                "daily_streams": r[6] or 0
            }
            for r in c.fetchall()
        ]

        conn.close()

        def _resolve_track_art(item: Dict[str, Any]) -> str:
            t_name = item.get("title", "")
            a_name = item.get("artist_name", "")
            fallback = item.pop("_artist_img", "") or ""
            key = f"{a_name.lower()}::{t_name.lower()}"
            if key in _TRACK_COVER_CACHE:
                return _TRACK_COVER_CACHE[key]
            try:
                q = urllib.parse.quote(f"{t_name} {a_name}")
                url = f"https://itunes.apple.com/search?term={q}&entity=song&limit=1"
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=4) as resp:
                    payload = json.loads(resp.read().decode("utf-8", "ignore"))
                    results = payload.get("results") or []
                    if results and results[0].get("artworkUrl100"):
                        art = results[0]["artworkUrl100"].replace("100x100bb", "600x600bb")
                        _TRACK_COVER_CACHE[key] = art
                        return art
            except Exception:
                pass
            if fallback:
                _TRACK_COVER_CACHE[key] = fallback
            return fallback

        with ThreadPoolExecutor(max_workers=10) as pool:
            b_covers = list(pool.map(_resolve_track_art, top_billions))
            v_covers = list(pool.map(_resolve_track_art, top_viral))
        for item, cov in zip(top_billions, b_covers):
            item["cover_url"] = cov
        for item, cov in zip(top_viral, v_covers):
            item["cover_url"] = cov

        res = {
            "top_albums": top_albums,
            "top_earners": earners,
            "top_billions": top_billions,
            "top_female": top_female,
            "top_viral": top_viral,
            "top_african": top_african,
            "top_asian": top_asian,
            "top_legends": top_legends,
            "top_us": top_us,
            "top_south_america": top_sa,
            "top_europe": top_europe
        }
        _HOME_SHELVES_CACHE["data"] = res
        _HOME_SHELVES_CACHE["timestamp"] = now
        return res
    except Exception as e:
        logger.error(f"Error fetching home shelves: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/spotify/grid")
def get_spotify_grid(
    limit: int = Query(40, ge=1, le=500, description="Items per page"),
    offset: int = Query(0, ge=0, description="Pagination offset"),
    filter: Optional[str] = Query(None, description="Filter category: african, global, 1b, 100m"),
    q: Optional[str] = Query(None, description="Search query"),
    country: Optional[str] = Query(None, description="Filter by artist country"),
    continent: Optional[str] = Query(None, description="Filter by continent"),
    min_listeners: Optional[int] = Query(None, description="Min monthly listeners"),
    max_listeners: Optional[int] = Query(None, description="Max monthly listeners"),
    genre: Optional[str] = Query(None, description="Filter by genre"),
    sort: Optional[str] = Query("streams", description="Sort by: streams, listeners, daily, 100m, name")
):
    """Returns Spotify Library Grid items with real Spotify API photos and streaming numbers."""
    return african_engine.get_spotify_grid_data(
        limit=limit,
        offset=offset,
        search=q,
        filter_type=filter,
        country=country,
        continent=continent,
        min_listeners=min_listeners,
        max_listeners=max_listeners,
        genre=genre,
        sort_by=sort
    )

@app.get("/api/spotify/grid/filters")
def get_spotify_grid_filters():
    """Returns distinct countries and genres available for filtering artists."""
    try:
        return {
            "countries": storage.get_distinct_countries(),
            "genres": storage.get_distinct_genres()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/spotify/image")
def get_spotify_image(id: str = Query(..., description="Spotify Artist or Track ID")):
    """
    On-demand official Spotify CDN image resolver.
    Checks SQLite database first, then falls back to Spotify oEmbed,
    caches the result in SQLite, and redirects to the official high-res photo.
    """
    cleaned_id = id.strip()
    if not cleaned_id:
        return RedirectResponse("/static/placeholder.png")

    existing_name = ""
    try:
        art = storage.get_artist_by_id(cleaned_id)
        if art:
            existing_name = art.get("name", "")
            if art.get("image_url"):
                return RedirectResponse(art["image_url"], status_code=307)
    except Exception:
        pass

    try:
        oembed = spotify.get_oembed(f"https://open.spotify.com/artist/{cleaned_id}")
        thumb = oembed.get("thumbnail_url")
        title = oembed.get("title") or existing_name or cleaned_id
        if thumb:
            storage.upsert_artist({"id": cleaned_id, "name": title, "image_url": thumb})
            return RedirectResponse(thumb, status_code=307)
    except Exception:
        pass

    return RedirectResponse("/static/placeholder.png", status_code=307)

@app.get("/api/african/milestones")
def get_african_milestones():
    """Returns historical streaming milestones (first to 100M, first to 1B, 3x 100M albums)."""
    return african_engine.get_milestones_info()

# ==========================================
# ChartMasters Scraper Endpoints
# ==========================================
@app.get("/api/chartmasters/artists")
def get_chartmasters_artists(limit: int = Query(100, ge=1, le=1000)):
    """Fetches all-time most streamed Spotify artists (ChartMasters with SQLite fallback)."""
    try:
        res = chartmasters.get_most_streamed_artists(limit=limit)
        if res:
            return res
    except Exception:
        pass
    # Fallback to verified SQLite database if ChartMasters blocks datacenter IPs (HTTP 403)
    try:
        conn = storage._get_connection()
        c = conn.cursor()
        c.execute("""
            SELECT name, total_streams, tracks_count,
                   tracks_over_100m, tracks_over_1b, country, flag, is_african
            FROM artists
            WHERE total_streams > 0
            ORDER BY total_streams DESC
            LIMIT ?
        """, (limit,))
        rows = c.fetchall()
        conn.close()
        return [
            {
                "rank": idx + 1,
                "name": r[0],
                "total_streams": r[1] or 0,
                "lead_streams": r[1] or 0,
                "feat_streams": 0,
                "tracks_count": r[2] or 0,
                "over_100m": r[3] or 0,
                "over_1b": r[4] or 0,
                "over_10m": 0,
                "over_1m": 0,
                "country": r[5],
                "flag": r[6],
                "is_african": bool(r[7]),
            }
            for idx, r in enumerate(rows)
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChartMasters error: {e}")

@app.get("/api/chartmasters/songs")
def get_chartmasters_songs(limit: int = Query(100, ge=1, le=4500)):
    """Fetches all-time most streamed Spotify songs (ChartMasters with SQLite fallback)."""
    try:
        res = chartmasters.get_most_streamed_songs(limit=limit)
        if res:
            return res
    except Exception:
        pass
    # Fallback to verified SQLite database if ChartMasters blocks datacenter IPs (HTTP 403)
    try:
        conn = storage._get_connection()
        c = conn.cursor()
        c.execute("""
            SELECT title, artist_name, total_streams, daily_streams, is_african
            FROM (
                SELECT title, artist_name, total_streams, daily_streams, is_african,
                       ROW_NUMBER() OVER (PARTITION BY LOWER(title) ORDER BY total_streams DESC) as rn
                FROM tracks
                WHERE total_streams > 0
            ) WHERE rn = 1
            ORDER BY total_streams DESC
            LIMIT ?
        """, (limit,))
        rows = c.fetchall()
        conn.close()
        return [
            {
                "rank": idx + 1,
                "title": r[0],
                "artist": r[1],
                "streams": r[2] or 0,
                "daily_streams": r[3] or 0,
                "release_year": None,
                "is_african": bool(r[4]),
                "country": None,
                "flag": None,
            }
            for idx, r in enumerate(rows)
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChartMasters error: {e}")

@app.get("/api/chartmasters/african/artists")
def get_chartmasters_african_artists():
    """Fetches all African superstars featured in ChartMasters all-time top streamed artists."""
    try:
        return chartmasters.get_african_artists()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChartMasters error: {e}")

@app.get("/api/chartmasters/african/songs")
def get_chartmasters_african_songs():
    """Fetches all African songs featured in ChartMasters top 4,000+ most streamed Spotify songs."""
    try:
        return chartmasters.get_african_songs()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChartMasters error: {e}")

# ==========================================
# Spotify Billions Club List (Targeting Google Ads Keywords)
# ==========================================
@app.get("/api/billions-club")
def get_billions_club(african_only: bool = Query(False, description="Filter only African artists in Billions Club")):
    """
    Returns the official Spotify Billions Club List (songs with >= 1,000,000,000 streams),
    including estimated payout metrics, daily velocity, and African milestone indicators.
    Falls back to SQLite if ChartMasters is unavailable.
    """
    billions = []
    try:
        cm_songs = chartmasters.get_most_streamed_songs(limit=4500, use_cache=True)
        billions = [s for s in cm_songs if s.is_over_1b]
        if african_only:
            billions = [s for s in billions if s.is_african]
    except Exception:
        billions = []

    if billions:
        results = []
        for idx, s in enumerate(billions, start=1):
            est_payout_low = int(s.streams * 0.0035)
            est_payout_high = int(s.streams * 0.0045)
            results.append({
                "billions_rank": idx,
                "global_rank": s.rank,
                "song": s.song,
                "artist": s.artist,
                "streams": s.streams,
                "daily_streams": s.daily_streams,
                "release_year": s.release_year,
                "is_african": s.is_african,
                "estimated_payout_usd": f"${est_payout_low:,} - ${est_payout_high:,}",
                "badge": "💎 1B Club"
            })
        return results

    # SQLite fallback when ChartMasters returns 403/timeout on Cloud Run
    try:
        with storage._get_connection() as conn:
            from scraper.african_music import ARTISTS_CATALOG
            afr_names = {
                a["name"].lower()
                for a in ARTISTS_CATALOG
                if a.get("country") in african_engine.AFRICAN_COUNTRIES
            }
            rows = conn.execute(
                """
                SELECT title, artist_name, total_streams, daily_streams
                FROM (
                    SELECT title, artist_name, total_streams, daily_streams,
                           ROW_NUMBER() OVER (PARTITION BY LOWER(title), LOWER(artist_name) ORDER BY total_streams DESC) as rn
                    FROM tracks
                    WHERE total_streams >= 1000000000
                ) WHERE rn = 1
                ORDER BY total_streams DESC
                LIMIT 2000
                """
            ).fetchall()
        results = []
        for g_idx, r in enumerate(rows, start=1):
            title, artist_name, streams, daily_s = r[0], r[1], int(r[2] or 0), int(r[3] or 0)
            is_afr = (artist_name or "").lower() in afr_names
            if african_only and not is_afr:
                continue
            est_payout_low = int(streams * 0.0035)
            est_payout_high = int(streams * 0.0045)
            results.append({
                "billions_rank": len(results) + 1,
                "global_rank": g_idx,
                "song": title,
                "artist": artist_name,
                "streams": streams,
                "daily_streams": daily_s,
                "release_year": "-",
                "is_african": is_afr,
                "estimated_payout_usd": f"${est_payout_low:,} - ${est_payout_high:,}",
                "badge": "💎 1B Club"
            })
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Billions Club error: {e}")

# ==========================================
# Real-Time Artist Tally & Head-to-Head Compare
# ==========================================
@app.get("/api/compare")
def compare_artists(artists: str = Query("Wizkid,Burna Boy,Davido", description="Comma-separated artist names or Spotify IDs")):
    """
    Real-time tally comparison of artists' total Spotify streams, daily velocities,
    milestone tracks (100M/1B), market shares, and gap projections.
    """
    try:
        artist_list = [a.strip() for a in artists.split(",") if a.strip()]
        return comparator.compare_artists(artist_list)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison error: {e}")

@app.get("/api/compare/albums")
def compare_albums(
    album1: str = Query("Raves & Roses", description="Title or query for first album"),
    album2: str = Query("Made In Lagos", description="Title or query for second album")
):
    """Head-to-head comparison between two albums: total streams, avg per track, and payouts."""
    res = comparator.compare_albums(album1, album2)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res

# ==========================================
# Interactive Spotify Royalty & Payout Calculator
# ==========================================
@app.get("/api/calculator/estimate")
def get_royalty_estimate(
    streams: int = Query(1000000, ge=1, description="Number of Spotify streams"),
    currency: str = Query("USD", description="Currency code: USD, EUR, GBP, NGN, ZAR, GHS")
):
    """Calculates gross royalties, rights splits (Master vs Publishing), and milestone stream targets."""
    return SpotifyRoyaltyCalculator.calculate(streams=streams, currency=currency)

@app.get("/api/calculator/earners")
def get_top_earners():
    """Returns estimated lifetime Spotify earnings for the top 10 African superstars."""
    return SpotifyRoyaltyCalculator.get_preloaded_african_earners()

# ==========================================
# Most Streamed African Albums Hub
# ==========================================
@app.get("/api/albums/african")
def get_african_albums(refresh: bool = False):
    """Returns all-time most streamed African albums dynamically pulled from Spotify and Kworb."""
    return album_scraper.get_dynamic_african_albums(refresh=refresh)

# ==========================================
# Audiomack & Cross-Platform African Music Endpoints
# ==========================================
@app.get("/api/audiomack/charts")
def get_audiomack_charts(limit: int = Query(20, ge=1, le=50)):
    """Fetches real-time official Audiomack Top Songs chart with playcounts and artwork."""
    return audiomack.get_top_charts(limit=limit)

@app.get("/api/audiomack/artists")
def get_audiomack_artists():
    """Fetches all-time total plays and follower counts for African music giants on Audiomack."""
    return audiomack.get_african_artists_plays()

@app.get("/api/african/cross-platform")
def get_african_cross_platform():
    """
    Unified Cross-Platform African Streaming Leaderboard comparing
    Spotify All-Time Streams vs. Audiomack Live Plays vs. Boomplay Milestones.
    """
    db_artists = storage.get_artists(is_african=True, limit=50)
    return audiomack.get_cross_platform_leaderboard(spotify_artists_data=db_artists)

# ==========================================
# Official YouTube Music Video & Streaming Intelligence Endpoints
# ==========================================
@app.get("/api/youtube/artist")
def get_youtube_artist(artist: str = Query("Burna Boy", description="Artist name or handle")):
    """
    Fetches official YouTube statistics for an artist:
    Total Music Video count, Total Channel Views, Subscriber Count, Handle, and bio.
    """
    return youtube.get_artist_channel_stats(artist)

@app.get("/api/youtube/videos")
def get_youtube_artist_videos(
    artist: str = Query("Burna Boy", description="Artist name"),
    limit: int = Query(10, ge=1, le=50, description="Max videos to return")
):
    """
    Fetches an artist's top-performing official music videos ordered by views:
    exact views, likes, comments, milestone badge, and direct embed/watch links.
    """
    return youtube.get_artist_top_videos(artist, max_results=limit)

@app.get("/api/youtube/track")
def get_youtube_track(
    title: str = Query(..., description="Track or song title"),
    artist: Optional[str] = Query(None, description="Artist name")
):
    """
    Fetches official music video statistics for a specific song (views, likes, comments).
    """
    res = youtube.get_music_video_by_title(title, artist_name=artist)
    if not res:
        raise HTTPException(status_code=404, detail="Official music video not found on YouTube.")
    return res

@app.get("/api/youtube/compare")
def compare_youtube_artists(
    artist1: str = Query("Wizkid", description="First artist name"),
    artist2: str = Query("Burna Boy", description="Second artist name")
):
    """
    Head-to-head YouTube comparison: Total Music Videos, Total Views, Subscribers, and Top Videos.
    """
    return youtube.compare_artists_youtube(artist1, artist2)

@app.get("/api/youtube/leaderboard")
def get_youtube_leaderboard():
    """
    Live African YouTube Streaming Leaderboard ranked by all-time video views and total video count.
    """
    return youtube.get_african_youtube_leaderboard()

@app.get("/api/cross-platform/unified")
def get_unified_cross_platform():
    """
    Unified 4-Platform Dominance Leaderboard:
    Spotify Streams + YouTube Views + Audiomack Plays + Boomplay Streams.
    """
    return youtube.get_unified_cross_platform_leaderboard()


# ==========================================
# Milestone Radar, Song Comparison & SEO Growth Endpoints
# ==========================================
@app.get("/api/milestones/radar")
def get_milestone_radar():
    """
    Returns tracks approaching 1 Billion (700M-999M), 500 Million (400M-499M),
    and 100 Million (75M-99M) with estimated days remaining and velocity.
    """
    return milestone_radar.get_radar()

@app.get("/api/timeline/song")
def get_song_milestone_timeline(
    q: str = Query(..., min_length=1, description="Song title or artist + song query"),
    target: Optional[int] = Query(None, description="Optional custom milestone target in streams (e.g. 100000000)")
):
    """Returns full milestone roadmap and ETA dates for a specific song."""
    return milestone_radar.get_song_timeline(q, target_milestone=target)

@app.get("/api/timeline/feed")
def get_timeline_feed(
    target: str = Query("100m", description="Milestone target: 100m, 500m, or 1b"),
    african_only: bool = Query(False, description="Filter African tracks only"),
    limit: int = Query(30, ge=1, le=100)
):
    """Returns live countdown list of songs racing toward 100M, 500M, or 1B."""
    return milestone_radar.get_timeline_feed(target=target, african_only=african_only, limit=limit)

@app.get("/api/milestones/fastest")
def get_fastest_to_one_billion():
    """Returns verified historical records for fastest songs to reach 1 Billion streams in Spotify history."""
    return FASTEST_TO_ONE_BILLION

@app.get("/api/compare/songs")
def compare_songs(
    song1: str = Query("Calm Down", description="Title or query for first song"),
    song2: str = Query("Water", description="Title or query for second song")
):
    """Head-to-head comparison between two songs: streams, daily velocity, payouts, and overtake forecasts."""
    res = milestone_radar.compare_songs(song1, song2)
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res

@app.get("/api/seo/growth")
def get_seo_growth_hub():
    """Returns Google Ads verified keyword search demand, competition metrics, and SERP rich snippet FAQs."""
    return {
        "keywords_demand": SEO_KEYWORD_DEMAND_DATA,
        "streaming_faqs": STREAMING_FAQS
    }

# ==========================================
# Database Management & Query Endpoints
# ==========================================
@app.get("/api/db/stats")
def get_database_stats():
    """Returns database size, record counts (artists, tracks, 100M songs), and last sync details."""
    return storage.get_db_stats()

@app.get("/api/db/artists")
def get_db_artists(
    african_only: bool = Query(False, description="Filter only African musicians"),
    search: Optional[str] = Query(None, description="Search artist name or country"),
    limit: int = Query(50, ge=1, le=200),
):
    """Queries stored artists directly from SQLite."""
    is_afr = True if african_only else None
    return storage.get_artists(is_african=is_afr, search=search, limit=limit)

@app.get("/api/db/tracks")
def get_db_tracks(
    over_100m: bool = Query(False, description="Filter tracks with >= 100M streams"),
    over_1b: bool = Query(False, description="Filter tracks with >= 1B streams"),
    african_only: bool = Query(False, description="Filter African songs"),
    artist_id: Optional[str] = Query(None, description="Filter by artist Spotify ID"),
    search: Optional[str] = Query(None, description="Search song title or artist"),
    limit: int = Query(100, ge=1, le=500),
):
    """Queries stored tracks directly from SQLite with filters."""
    is_100m = True if over_100m else None
    is_1b = True if over_1b else None
    is_afr = True if african_only else None
    return storage.get_tracks(
        is_over_100m=is_100m,
        is_over_1b=is_1b,
        is_african=is_afr,
        artist_id=artist_id,
        search=search,
        limit=limit,
    )

@app.get("/api/db/milestones")
def get_db_milestones():
    """Queries verified African streaming milestones stored in SQLite."""
    return storage.get_milestones()

@app.post("/api/db/sync")
def trigger_database_sync(sync_chartmasters: bool = Query(True)):
    """Triggers a background or immediate full database sync from Spotify, Kworb, and ChartMasters."""
    try:
        res = run_full_db_sync(
            storage=storage,
            kworb=kworb,
            spotify=spotify,
            african_engine=african_engine,
            chartmasters=chartmasters,
            sync_chartmasters=sync_chartmasters,
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database sync failed: {e}")

# ==========================================
# Google Cloud Firestore (Firebase) Endpoints
# ==========================================
@app.get("/api/firebase/stats")
def get_firebase_stats():
    """Returns Cloud Firestore connection status, collections, and synchronization metadata."""
    try:
        return fb_sync.get_firestore_stats()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Firebase stats error: {e}")

@app.post("/api/firebase/sync")
def trigger_firebase_sync(track_limit: int = Query(500, ge=50, le=2500)):
    """Pushes artists, tracks, milestones, and billions club to Cloud Firestore."""
    try:
        return fb_sync.sync_all(track_limit=track_limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Firebase sync error: {e}")

@app.get("/api/spotify/search")
def spotify_search(
    q: str = Query(..., description="Search query for artist, track, or album"),
    type: str = Query("artist,track", description="artist, track, or album"),
    limit: int = Query(10, ge=1, le=50),
):
    """Searches official Spotify catalog using your connected Spotify API credentials."""
    return spotify.search(query=q, search_type=type, limit=limit)

@app.get("/api/spotify/artist/{artist_id}")
def get_spotify_artist(artist_id: str):
    """Fetches official artist profile and albums from Spotify Web API."""
    profile = spotify.get_artist(artist_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Artist not found on Spotify")
    albums = spotify.get_artist_albums(artist_id, limit=10)
    profile["albums"] = albums
    return profile

@app.get("/api/spotify/track/{track_id}")
def get_spotify_track(track_id: str):
    """Fetches official track metadata from Spotify Web API."""
    track = spotify.get_track(track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found on Spotify")
    return track

@app.get("/api/live/status")
def get_live_status():
    """Returns background monitor status, poll count, and recent diff events."""
    return {
        "running": monitor._running,
        "poll_interval_seconds": monitor.poll_interval,
        "monitored_countries": monitor.countries,
        "last_poll_time": monitor.last_poll_time,
        "total_polls": monitor.poll_count,
        "recent_events": monitor.recent_events[:15],
    }

@app.post("/api/live/poll")
def trigger_live_poll(country: str = "global"):
    """Manually triggers an immediate live poll and returns detected diffs."""
    diff = monitor.check_for_updates(country=country)
    return {"status": "ok", "country": country, "diff": diff}

@app.get("/api/export/{fmt}")
def export_data(
    fmt: str,
    type: str = Query("daily", pattern="^(daily|weekly|artists|listeners|african-100m|african-artists)$"),
    country: str = Query("global"),
):
    """Exports charts or artists to CSV or JSON."""
    if fmt == "csv":
        if type == "daily":
            chart = kworb.get_daily_chart(country=country)
            csv_str = storage.export_chart_to_csv_string(chart)
            filename = f"spotify_{country}_daily_chart.csv"
        elif type == "weekly":
            chart = kworb.get_weekly_chart(country=country)
            csv_str = storage.export_chart_to_csv_string(chart)
            filename = f"spotify_{country}_weekly_chart.csv"
        elif type == "artists":
            artists = kworb.get_top_artists(limit=200)
            csv_str = storage.export_artists_to_csv_string(artists)
            filename = "spotify_top_streamed_artists.csv"
        elif type == "listeners":
            listeners = kworb.get_top_listeners(limit=200)
            csv_str = storage.export_listeners_to_csv_string(listeners)
            filename = "spotify_monthly_listeners.csv"
        elif type == "african-100m":
            tracks = african_engine.get_all_100m_tracks()
            import io, csv
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["Rank", "Artist", "Country", "Song Title", "Role", "Total Streams", "Daily Streams", "Spotify URL"])
            for t in tracks:
                w.writerow([t["rank"], t["artist"], t["country"], t["title"], t["role"], t["streams"], t["daily_streams"], t.get("spotify_url", "")])
            csv_str = out.getvalue()
            filename = "african_100m_spotify_tracks.csv"
        elif type == "african-artists":
            artists_list = african_engine.get_african_artists_live_stats()
            import io, csv
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(["Rank", "Artist", "Country", "Genre", "Total Streams", "Daily Streams", "Tracks Over 100M", "Top Track"])
            for a in artists_list:
                w.writerow([a["african_rank"], a["artist_name"], a["country"], a["genre"], a["total_streams"], a["daily_streams"], a["tracks_over_100m"], a.get("top_track", "")])
            csv_str = out.getvalue()
            filename = "african_artists_stream_leaderboard.csv"
        else:
            raise HTTPException(status_code=400, detail="Unknown export type")

        return PlainTextResponse(
            content=csv_str,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    elif fmt == "json":
        if type in ("daily", "weekly"):
            data = kworb.get_daily_chart(country=country) if type == "daily" else kworb.get_weekly_chart(country=country)
            return JSONResponse(content=data.dict())
        elif type == "artists":
            data = kworb.get_top_artists(limit=200)
            return JSONResponse(content=[a.dict() for a in data])
        elif type == "listeners":
            data = kworb.get_top_listeners(limit=200)
            return JSONResponse(content=[l.dict() for l in data])
        elif type == "african-100m":
            data = african_engine.get_all_100m_tracks()
            return JSONResponse(content=data)
        elif type == "african-artists":
            data = african_engine.get_african_artists_live_stats()
            return JSONResponse(content=data)

    raise HTTPException(status_code=400, detail="Invalid format. Use 'csv' or 'json'.")

@app.websocket("/ws/live")
async def websocket_live_stream(websocket: WebSocket):
    """Real-time WebSocket endpoint for instant live streaming chart updates."""
    await websocket.accept()
    active_websockets.append(websocket)
    # Send initial status
    await websocket.send_json({
        "type": "connected",
        "message": "Connected to Spotify & Kworb Live Stream",
        "last_poll_time": monitor.last_poll_time,
        "recent_events": monitor.recent_events[:5],
    })
    try:
        while True:
            # Keep connection open and receive any client ping
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        active_websockets.remove(websocket)

# --- Admin & Daily Automation Endpoints ---

@app.get("/api/admin/reconcile-tracks")
@app.post("/api/admin/reconcile-tracks")
def admin_reconcile_tracks():
    """
    Instantly reconciles artists.tracks_count, tracks_over_100m, and tracks_over_1b
    against all tracks currently stored in the database.
    """
    return track_updater.reconcile_from_db()

@app.get("/api/admin/sync-daily-tracks")
@app.post("/api/admin/sync-daily-tracks")
def admin_sync_daily_tracks(limit: int = Query(50, ge=1, le=500, description="Number of zero-track artists to sync")):
    """
    Runs the daily update process to fetch discographies and tracks for top artists
    whose tracks count is missing or zero.
    """
    return track_updater.run_daily_update(limit=limit)

@app.get("/api/admin/ultimate-scrape")
@app.post("/api/admin/ultimate-scrape")
def admin_ultimate_scrape(
    limit: int = Query(50, ge=1, le=1000, description="Number of artists to sync"),
    workers: int = Query(6, ge=1, le=12, description="Parallel worker threads")
):
    """
    Triggers the high-speed Ultimate Scraper to download tracks, daily streams, 
    and album charts from Kworb.
    """
    from scraper.ultimate_scraper import UltimateScraper
    scraper = UltimateScraper(storage=storage, max_workers=workers)
    return scraper.run(limit=limit)

# Mount static files for Web UI
static_dir = BASE_DIR / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

@app.get("/", response_class=HTMLResponse)
def index_page():
    index_file = static_dir / "index.html"
    if index_file.exists():
        return FileResponse(
            str(index_file),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"}
        )
    return HTMLResponse("<h1>mama.stream API running</h1>")
