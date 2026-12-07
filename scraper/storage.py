import csv
import io
import os
import re
import json
import sqlite3
from typing import List, Dict, Any, Optional
import datetime
from pathlib import Path

from scraper.config import SQLITE_DB_PATH
from scraper.models import ChartResponse, ChartEntry, ArtistStreamEntry, ListenerEntry, ChartMastersArtist, ChartMastersSong


class StorageEngine:
    """Production SQLite database and file export manager for SpotKworb analytics."""

    def __init__(self, db_path: str = SQLITE_DB_PATH):
        self.db_path = db_path
        self._african_albums_cache = None
        self._shared_conn = sqlite3.connect(":memory:", check_same_thread=False) if db_path == ":memory:" else None
        if self._shared_conn:
            self._shared_conn.row_factory = sqlite3.Row
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        if self._shared_conn:
            return self._shared_conn
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        # WAL mode allows concurrent readers + 1 writer (safe under gunicorn multi-worker)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
        except sqlite3.DatabaseError:
            try:
                conn.execute("PRAGMA writable_schema=ON")
                conn.execute("DELETE FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'")
                conn.execute("PRAGMA writable_schema=RESET")
                conn.commit()
                conn.close()
                conn = sqlite3.connect(self.db_path, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
            except Exception:
                pass
        return conn

    def _init_db(self):
        """Initializes all relational tables and optimized indexes."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 1. Artists Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS artists (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    country TEXT,
                    flag TEXT,
                    genre TEXT,
                    image_url TEXT,
                    total_streams INTEGER DEFAULT 0,
                    daily_streams INTEGER DEFAULT 0,
                    monthly_listeners INTEGER DEFAULT 0,
                    tracks_count INTEGER DEFAULT 0,
                    tracks_over_100m INTEGER DEFAULT 0,
                    tracks_over_1b INTEGER DEFAULT 0,
                    is_african INTEGER DEFAULT 0,
                    spotify_url TEXT,
                    updated_at TEXT NOT NULL
                )
            """)

            # 2. Tracks Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tracks (
                    id TEXT PRIMARY KEY,
                    artist_id TEXT,
                    artist_name TEXT,
                    title TEXT NOT NULL,
                    total_streams INTEGER DEFAULT 0,
                    daily_streams INTEGER DEFAULT 0,
                    is_lead INTEGER DEFAULT 1,
                    is_over_100m INTEGER DEFAULT 0,
                    is_over_1b INTEGER DEFAULT 0,
                    is_african INTEGER DEFAULT 0,
                    spotify_url TEXT,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(artist_id) REFERENCES artists(id)
                )
            """)

            # 3. Historical Milestones Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS historical_milestones (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    milestone TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    artist_id TEXT,
                    track TEXT NOT NULL,
                    year TEXT NOT NULL,
                    category TEXT,
                    badge TEXT,
                    details TEXT
                )
            """)

            # 4. ChartMasters All-Time Rankings Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chartmasters_rankings (
                    rank INTEGER PRIMARY KEY,
                    artist TEXT NOT NULL,
                    total_streams INTEGER DEFAULT 0,
                    lead_streams INTEGER DEFAULT 0,
                    feat_streams INTEGER DEFAULT 0,
                    tracks_count INTEGER,
                    tracks_over_1b INTEGER,
                    tracks_over_100m INTEGER,
                    is_african INTEGER DEFAULT 0,
                    country TEXT,
                    updated_at TEXT NOT NULL
                )
            """)

            # 5. Chart Snapshots Table (Time-Series)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chart_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    chart_type TEXT NOT NULL,
                    country TEXT NOT NULL,
                    rank INTEGER NOT NULL,
                    previous_rank INTEGER,
                    change TEXT,
                    track_id TEXT,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    artist_id TEXT,
                    daily_streams INTEGER DEFAULT 0,
                    daily_streams_change INTEGER DEFAULT 0,
                    seven_day_streams INTEGER DEFAULT 0,
                    total_streams INTEGER DEFAULT 0
                )
            """)

            # 6. Artist Snapshots Table (Time-Series)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS artist_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    artist_id TEXT,
                    artist_name TEXT NOT NULL,
                    metric_type TEXT NOT NULL,
                    rank INTEGER NOT NULL,
                    monthly_listeners INTEGER DEFAULT 0,
                    total_streams INTEGER DEFAULT 0,
                    daily_streams INTEGER DEFAULT 0
                )
            """)

            # 7. Sync Logs Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sync_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    records_synced INTEGER DEFAULT 0,
                    message TEXT
                )
            """)

            # 8. Albums Table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS albums (
                    id TEXT PRIMARY KEY,
                    artist_id TEXT,
                    artist_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    release_year INTEGER,
                    total_streams INTEGER DEFAULT 0,
                    daily_streams INTEGER DEFAULT 0,
                    track_count INTEGER DEFAULT 0,
                    badge TEXT,
                    cover_url TEXT,
                    spotify_url TEXT,
                    is_african INTEGER DEFAULT 0,
                    top_hits TEXT,
                    updated_at TEXT NOT NULL
                )
            """)

            # Indexes for ultra-fast queries
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_artists_african ON artists (is_african, total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracks_100m ON tracks (is_over_100m, total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tracks_artist ON tracks (artist_id, total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_albums_streams ON albums (total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_albums_title ON albums (title, total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_albums_artist ON albums (artist_name, total_streams DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_chart_track ON chart_snapshots (track_id, timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_chart_lookup ON chart_snapshots (chart_type, country, timestamp)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_artist_lookup ON artist_snapshots (artist_id, timestamp)")
            conn.commit()

        self._seed_albums_if_empty()

    # ==========================================================
    # Artists CRUD
    # ==========================================================
    def upsert_artist(self, artist_data: Dict[str, Any]):
        """Inserts or updates an artist record in the database."""
        self.upsert_artists_batch([artist_data])

    def upsert_artists_batch(self, artists_list: List[Dict[str, Any]]) -> int:
        """Efficiently batch-inserts or updates a list of artists within a single transaction."""
        if not artists_list:
            return 0
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = []
        for a in artists_list:
            records.append((
                a["id"],
                a["name"],
                a.get("country"),
                a.get("flag"),
                a.get("genre"),
                a.get("image_url"),
                a.get("total_streams", 0),
                a.get("daily_streams", 0),
                a.get("monthly_listeners", 0),
                a.get("tracks_count", 0),
                a.get("tracks_over_100m", 0),
                a.get("tracks_over_1b", 0),
                1 if (a.get("is_african") or a.get("country") or "african" in str(a.get("record", "")).lower() or a.get("flag") in ["🇳🇬", "🇿🇦", "🇬🇭", "🇰🇪", "🇹🇿"]) else 0,
                a.get("spotify_url", f"https://open.spotify.com/artist/{a['id']}"),
                now_ts
            ))

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO artists (
                    id, name, country, flag, genre, image_url,
                    total_streams, daily_streams, monthly_listeners,
                    tracks_count, tracks_over_100m, tracks_over_1b,
                    is_african, spotify_url, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = case when length(excluded.name) > 0 and excluded.name != excluded.id then excluded.name else artists.name end,
                    country = coalesce(nullif(excluded.country, ''), artists.country),
                    flag = coalesce(nullif(excluded.flag, ''), artists.flag),
                    genre = coalesce(nullif(excluded.genre, ''), artists.genre),
                    image_url = coalesce(nullif(excluded.image_url, ''), artists.image_url),
                    total_streams = case when excluded.total_streams > 0 then excluded.total_streams else artists.total_streams end,
                    daily_streams = case when excluded.daily_streams > 0 then excluded.daily_streams else artists.daily_streams end,
                    monthly_listeners = coalesce(excluded.monthly_listeners, artists.monthly_listeners),
                    tracks_count = case when excluded.tracks_count > 0 then excluded.tracks_count else artists.tracks_count end,
                    tracks_over_100m = case when excluded.tracks_over_100m > 0 then excluded.tracks_over_100m else artists.tracks_over_100m end,
                    tracks_over_1b = case when excluded.tracks_over_1b > 0 then excluded.tracks_over_1b else artists.tracks_over_1b end,
                    is_african = case when excluded.is_african != 0 then excluded.is_african else artists.is_african end,
                    spotify_url = coalesce(nullif(excluded.spotify_url, ''), artists.spotify_url),
                    updated_at = excluded.updated_at
            """, records)
            conn.commit()
        return len(records)

    _CONTINENT_COUNTRIES = {
        "africa": ["Nigeria", "South Africa", "Ghana", "Tanzania", "Kenya", "Senegal", "Ivory Coast", "Cameroon", "Congo", "Egypt", "Morocco", "Uganda", "Mali", "Algeria", "Benin", "Togo", "Zimbabwe", "Zambia"],
        "north america": ["United States", "Canada", "Mexico", "Puerto Rico", "Jamaica", "Barbados", "Trinidad and Tobago", "Dominican Republic", "Cuba", "Bahamas", "Panama"],
        "south america": ["Brazil", "Colombia", "Argentina", "Chile", "Peru", "Venezuela", "Ecuador", "Uruguay"],
        "europe": ["United Kingdom", "France", "Germany", "Spain", "Italy", "Sweden", "Netherlands", "Norway", "Ireland", "Belgium", "Portugal", "Denmark", "Switzerland", "Poland", "Romania", "Ukraine", "Greece", "Austria"],
        "asia": ["South Korea", "India", "Japan", "Philippines", "Indonesia", "Thailand", "China", "Vietnam", "Pakistan", "Israel", "Turkey", "Taiwan", "Malaysia"],
        "oceania": ["Australia", "New Zealand"],
    }

    def _apply_artist_filters(
        self,
        query: str,
        params: List[Any],
        is_african: Optional[bool] = None,
        search: Optional[str] = None,
        min_streams: Optional[int] = None,
        country: Optional[str] = None,
        continent: Optional[str] = None,
        min_listeners: Optional[int] = None,
        max_listeners: Optional[int] = None,
        genre: Optional[str] = None,
    ):
        if is_african is not None:
            query += " AND is_african = ?"
            params.append(1 if is_african else 0)
        if min_streams is not None:
            query += " AND total_streams >= ?"
            params.append(min_streams)
        if country:
            query += " AND country = ?"
            params.append(country)
        if continent:
            c_key = continent.strip().lower()
            c_list = self._CONTINENT_COUNTRIES.get(c_key, [])
            if c_list:
                placeholders = ",".join("?" for _ in c_list)
                query += f" AND country IN ({placeholders})"
                params.extend(c_list)
        if min_listeners is not None:
            query += " AND monthly_listeners >= ?"
            params.append(min_listeners)
        if max_listeners is not None:
            query += " AND monthly_listeners < ?"
            params.append(max_listeners)
        if genre:
            query += " AND genre LIKE ?"
            params.append(f"%{genre}%")
        if search:
            query += " AND (name LIKE ? OR country LIKE ? OR genre LIKE ?)"
            s_param = f"%{search}%"
            params.extend([s_param, s_param, s_param])
        return query, params

    def get_artists(
        self,
        is_african: Optional[bool] = None,
        search: Optional[str] = None,
        min_streams: Optional[int] = None,
        country: Optional[str] = None,
        continent: Optional[str] = None,
        min_listeners: Optional[int] = None,
        max_listeners: Optional[int] = None,
        genre: Optional[str] = None,
        sort_by: Optional[str] = "streams",
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Queries artists from the database with filtering, sorting, and pagination."""
        query = "SELECT * FROM artists WHERE 1=1"
        params: List[Any] = []
        query, params = self._apply_artist_filters(
            query, params,
            is_african=is_african, search=search, min_streams=min_streams,
            country=country, continent=continent,
            min_listeners=min_listeners, max_listeners=max_listeners, genre=genre
        )

        if sort_by == "daily":
            order_clause = "daily_streams DESC, total_streams DESC"
        elif sort_by == "listeners":
            order_clause = "monthly_listeners DESC, total_streams DESC"
        elif sort_by == "100m":
            order_clause = "tracks_over_100m DESC, total_streams DESC"
        elif sort_by == "name":
            order_clause = "name ASC"
        else:
            order_clause = "total_streams DESC"

        query += f" ORDER BY {order_clause} LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def _seed_albums_if_empty(self):
        """Auto-seed verified all-time albums into the database from cache."""
        try:
            with self._get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM albums")
                count = cur.fetchone()[0]
                if count == 0:
                    cache_path = os.path.join(os.path.dirname(__file__), "..", "data", "african_albums_cache.json")
                    if os.path.exists(cache_path):
                        with open(cache_path, "r", encoding="utf-8") as f:
                            albums_data = json.load(f)
                        self.upsert_albums_batch(albums_data)
        except Exception as e:
            pass

    def upsert_album(self, album_data: Dict[str, Any]):
        """Inserts or updates a single studio album record."""
        self.upsert_albums_batch([album_data])

    def upsert_albums_batch(self, albums_list: List[Dict[str, Any]]) -> int:
        """Efficiently batch-inserts or updates studio albums."""
        if not albums_list:
            return 0
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = []
        for a in albums_list:
            top_hits = a.get("top_hits", [])
            top_hits_str = json.dumps(top_hits) if isinstance(top_hits, list) else str(top_hits or "")
            records.append((
                a.get("id") or f"album_{abs(hash(a.get('title', ''))) % 10000000}",
                a.get("artist_id"),
                a.get("artist_name") or a.get("artist", "Unknown"),
                a.get("title", "Unknown Album"),
                int(a.get("release_year") or a.get("release_date") or 0) if str(a.get("release_year") or a.get("release_date") or "").isdigit() else None,
                int(a.get("total_streams", 0) or 0),
                int(a.get("daily_streams", 0) or 0),
                int(a.get("track_count") or a.get("total_tracks", 0) or 0),
                a.get("badge") or a.get("record", "💿 Studio Album"),
                a.get("cover_url", ""),
                a.get("spotify_url", ""),
                1 if (a.get("is_african") or a.get("country") or "african" in str(a.get("record", "")).lower() or a.get("flag") in ["🇳🇬", "🇿🇦", "🇬🇭", "🇰🇪", "🇹🇿"]) else 0,
                top_hits_str,
                now_ts
            ))

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO albums (
                    id, artist_id, artist_name, title, release_year,
                    total_streams, daily_streams, track_count, badge,
                    cover_url, spotify_url, is_african, top_hits, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    artist_name = coalesce(excluded.artist_name, albums.artist_name),
                    title = coalesce(excluded.title, albums.title),
                    release_year = coalesce(excluded.release_year, albums.release_year),
                    total_streams = case when excluded.total_streams > 0 then excluded.total_streams else albums.total_streams end,
                    daily_streams = case when excluded.daily_streams > 0 then excluded.daily_streams else albums.daily_streams end,
                    track_count = case when excluded.track_count > 0 then excluded.track_count else albums.track_count end,
                    badge = coalesce(excluded.badge, albums.badge),
                    cover_url = coalesce(nullif(excluded.cover_url, ''), albums.cover_url),
                    spotify_url = coalesce(nullif(excluded.spotify_url, ''), albums.spotify_url),
                    is_african = coalesce(excluded.is_african, albums.is_african),
                    top_hits = coalesce(excluded.top_hits, albums.top_hits),
                    updated_at = excluded.updated_at
            """, records)
            conn.commit()
        return len(records)

    def get_albums(
        self,
        search: Optional[str] = None,
        artist_id: Optional[str] = None,
        is_african: Optional[bool] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Queries studio albums from database with optional search and filters."""
        query = "SELECT * FROM albums WHERE 1=1"
        params: List[Any] = []

        if artist_id:
            query += " AND artist_id = ?"
            params.append(artist_id)

        if is_african is not None:
            query += " AND is_african = ?"
            params.append(1 if is_african else 0)

        if search:
            query += " AND (title LIKE ? OR artist_name LIKE ?)"
            s_param = f"%{search}%"
            params.extend([s_param, s_param])

        query += " ORDER BY total_streams DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = [dict(r) for r in cursor.fetchall()]

        for r in rows:
            if r.get("top_hits"):
                try:
                    r["top_hits"] = json.loads(r["top_hits"])
                except Exception:
                    pass
        return rows

    def get_album_by_id_or_title(self, identifier: str) -> Optional[Dict[str, Any]]:
        """Fetches a single album by exact ID or case-insensitive title."""
        if not identifier:
            return None
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM albums WHERE id = ? OR LOWER(title) = LOWER(?) ORDER BY total_streams DESC LIMIT 1",
                (identifier, identifier)
            )
            row = cursor.fetchone()
            if not row:
                cursor.execute(
                    "SELECT * FROM albums WHERE LOWER(title) LIKE LOWER(?) ORDER BY total_streams DESC LIMIT 1",
                    (f"%{identifier}%",)
                )
                row = cursor.fetchone()
            if row:
                d = dict(row)
                if d.get("top_hits"):
                    try:
                        d["top_hits"] = json.loads(d["top_hits"])
                    except Exception:
                        pass
                return d
        return None

    def get_track_by_id(self, track_id: str) -> Optional[Dict[str, Any]]:
        """Fetches a single track by exact ID or title."""
        if not track_id:
            return None
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM tracks WHERE id = ? OR LOWER(title) = LOWER(?) ORDER BY total_streams DESC LIMIT 1",
                (track_id, track_id)
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_search_suggestions(self, query: str, limit: int = 8) -> Dict[str, Any]:
        """Fast autocomplete suggestion query across artists, albums, and tracks ordered by relevance."""
        clean_q = query.strip()
        if not clean_q:
            return {"query": "", "artists": [], "albums": [], "tracks": []}

        # Token normalization: split on hyphens and whitespace to match punctuation variations
        tokens = [t for t in re.split(r'[-\s_]+', clean_q) if t]
        normalized_q = " ".join(tokens)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            # 1. Artists search (exact match > prefix match > substring match, ranked by streams)
            art_sql = """
                SELECT id, name, country, flag, genre, image_url, total_streams, daily_streams, is_african
                FROM artists
                WHERE name LIKE ? OR id = ?
                ORDER BY
                    CASE
                        WHEN LOWER(name) = LOWER(?) THEN 1
                        WHEN LOWER(name) LIKE LOWER(? || '%') THEN 2
                        ELSE 3
                    END,
                    total_streams DESC
                LIMIT 3
            """
            artist_rows = cursor.execute(
                art_sql,
                (f"%{clean_q}%", clean_q, clean_q, clean_q)
            ).fetchall()

            # If no matches found with raw query and query had hyphens/spaces, try token match
            if not artist_rows and len(tokens) > 1:
                token_clauses = " AND ".join(["name LIKE ?" for _ in tokens])
                token_params = [f"%{t}%" for t in tokens]
                art_token_sql = f"""
                    SELECT id, name, country, flag, genre, image_url, total_streams, daily_streams, is_african
                    FROM artists
                    WHERE {token_clauses}
                    ORDER BY total_streams DESC
                    LIMIT 3
                """
                artist_rows = cursor.execute(art_token_sql, token_params).fetchall()

            artists = [dict(r) for r in artist_rows]

            # 2. Albums search (exact match > prefix match > substring match, ranked by total_streams)
            alb_sql = """
                SELECT id, artist_id, artist_name, title, release_year, total_streams, track_count, badge, cover_url, spotify_url, is_african
                FROM albums
                WHERE title LIKE ? OR artist_name LIKE ?
                ORDER BY
                    CASE
                        WHEN LOWER(title) = LOWER(?) THEN 1
                        WHEN LOWER(title) LIKE LOWER(? || '%') THEN 2
                        ELSE 3
                    END,
                    total_streams DESC
                LIMIT 3
            """
            album_rows = cursor.execute(
                alb_sql,
                (f"%{clean_q}%", f"%{clean_q}%", clean_q, clean_q)
            ).fetchall()

            if not album_rows and len(tokens) > 1:
                token_clauses = " AND ".join(["(title LIKE ? OR artist_name LIKE ?)" for _ in tokens])
                token_params = []
                for t in tokens:
                    token_params.extend([f"%{t}%", f"%{t}%"])
                alb_token_sql = f"""
                    SELECT id, artist_id, artist_name, title, release_year, total_streams, track_count, badge, cover_url, spotify_url, is_african
                    FROM albums
                    WHERE {token_clauses}
                    ORDER BY total_streams DESC
                    LIMIT 3
                """
                album_rows = cursor.execute(alb_token_sql, token_params).fetchall()

            albums = [dict(r) for r in album_rows]

            # Fallback to cache if database albums yielded fewer than 2 results
            if len(albums) < 2:
                if self._african_albums_cache is None:
                    cache_path = os.path.join(os.path.dirname(__file__), "..", "data", "african_albums_cache.json")
                    if os.path.exists(cache_path):
                        try:
                            with open(cache_path, "r", encoding="utf-8") as f:
                                self._african_albums_cache = json.load(f)
                        except Exception:
                            self._african_albums_cache = []
                    else:
                        self._african_albums_cache = []

                existing_titles = {a.get("title", "").strip().lower() for a in albums}
                q_low = clean_q.lower()
                for ca in (self._african_albums_cache or []):
                    c_title = ca.get("title", "").strip()
                    c_artist = ca.get("artist", "").strip()
                    if (q_low in c_title.lower() or q_low in c_artist.lower()) and c_title.lower() not in existing_titles:
                        albums.append({
                            "id": ca.get("id") or f"album_{abs(hash(c_title)) % 10000000}",
                            "artist_id": ca.get("artist_id"),
                            "artist_name": c_artist,
                            "title": c_title,
                            "release_year": ca.get("release_year"),
                            "total_streams": ca.get("total_streams", 0),
                            "track_count": ca.get("track_count", 0),
                            "badge": ca.get("record") or ca.get("badge") or "💿 Studio Album",
                            "cover_url": ca.get("cover_url", ""),
                            "spotify_url": ca.get("spotify_url", ""),
                            "is_african": 1
                        })
                        existing_titles.add(c_title.lower())
                        if len(albums) >= 3:
                            break

            # 3. Tracks search
            trk_sql = """
                SELECT id, artist_id, artist_name, title, total_streams, daily_streams, spotify_url, is_african
                FROM tracks
                WHERE title LIKE ? OR artist_name LIKE ?
                ORDER BY
                    CASE
                        WHEN LOWER(title) = LOWER(?) THEN 1
                        WHEN LOWER(title) LIKE LOWER(? || '%') THEN 2
                        ELSE 3
                    END,
                    total_streams DESC
                LIMIT 3
            """
            track_rows = cursor.execute(
                trk_sql,
                (f"%{clean_q}%", f"%{clean_q}%", clean_q, clean_q)
            ).fetchall()

            if not track_rows and len(tokens) > 1:
                token_clauses = " AND ".join(["(title LIKE ? OR artist_name LIKE ?)" for _ in tokens])
                token_params = []
                for t in tokens:
                    token_params.extend([f"%{t}%", f"%{t}%"])
                trk_token_sql = f"""
                    SELECT id, artist_id, artist_name, title, total_streams, daily_streams, spotify_url, is_african
                    FROM tracks
                    WHERE {token_clauses}
                    ORDER BY total_streams DESC
                    LIMIT 3
                """
                track_rows = cursor.execute(trk_token_sql, token_params).fetchall()

            tracks = [dict(r) for r in track_rows]

            return {
                "query": clean_q,
                "artists": artists,
                "albums": albums,
                "tracks": tracks
            }

    def get_artists_count(
        self,
        is_african: Optional[bool] = None,
        search: Optional[str] = None,
        min_streams: Optional[int] = None,
        country: Optional[str] = None,
        continent: Optional[str] = None,
        min_listeners: Optional[int] = None,
        max_listeners: Optional[int] = None,
        genre: Optional[str] = None
    ) -> int:
        """Returns total count of artists matching the filters."""
        query = "SELECT COUNT(*) as cnt FROM artists WHERE 1=1"
        params: List[Any] = []
        query, params = self._apply_artist_filters(
            query, params,
            is_african=is_african, search=search, min_streams=min_streams,
            country=country, continent=continent,
            min_listeners=min_listeners, max_listeners=max_listeners, genre=genre
        )

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            row = cursor.fetchone()
            return row["cnt"] if row else 0

    def get_distinct_countries(self) -> List[Dict[str, Any]]:
        """Returns distinct countries with flags and artist counts."""
        query = """
            SELECT country, flag, COUNT(*) as artist_count, SUM(total_streams) as total_streams
            FROM artists 
            WHERE country IS NOT NULL AND country != ''
            GROUP BY country
            ORDER BY artist_count DESC, total_streams DESC
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            return [dict(r) for r in cursor.fetchall()]

    def get_distinct_genres(self) -> List[str]:
        """Returns distinct genres available."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT genre FROM artists WHERE genre IS NOT NULL AND genre != ''")
            raw_genres = [r[0] for r in cursor.fetchall()]
        genres = set()
        for g in raw_genres:
            for part in g.replace("/", ",").split(","):
                part_clean = part.strip()
                if part_clean and len(part_clean) > 2:
                    genres.add(part_clean)
        return sorted(list(genres))

    def get_artist_by_id(self, artist_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM artists WHERE id = ?", (artist_id,))
            row = cursor.fetchone()
            if row:
                return dict(row)
            # Fallback by name
            cursor.execute("SELECT * FROM artists WHERE LOWER(name) = LOWER(?) LIMIT 1", (artist_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_artist_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        clean = name.strip()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM artists WHERE LOWER(name) = LOWER(?) LIMIT 1", (clean,))
            row = cursor.fetchone()
            if not row:
                cursor.execute("SELECT * FROM artists WHERE name LIKE ? ORDER BY total_streams DESC LIMIT 1", (f"%{clean}%",))
                row = cursor.fetchone()
            return dict(row) if row else None

    # ==========================================================
    # Tracks CRUD
    # ==========================================================
    def upsert_track(self, track_data: Dict[str, Any]):
        """Inserts or updates a song in the database."""
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        total_streams = track_data.get("total_streams", 0)
        is_100m = 1 if total_streams >= 100_000_000 else 0
        is_1b = 1 if total_streams >= 1_000_000_000 else 0

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO tracks (
                    id, artist_id, artist_name, title, total_streams, daily_streams,
                    is_lead, is_over_100m, is_over_1b, is_african, spotify_url, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    artist_id = excluded.artist_id,
                    artist_name = excluded.artist_name,
                    title = excluded.title,
                    total_streams = excluded.total_streams,
                    daily_streams = excluded.daily_streams,
                    is_lead = excluded.is_lead,
                    is_over_100m = excluded.is_over_100m,
                    is_over_1b = excluded.is_over_1b,
                    is_african = excluded.is_african,
                    spotify_url = excluded.spotify_url,
                    updated_at = excluded.updated_at
            """, (
                track_data["id"],
                track_data.get("artist_id"),
                track_data.get("artist_name"),
                track_data["title"],
                total_streams,
                track_data.get("daily_streams", 0),
                1 if track_data.get("is_lead", True) else 0,
                is_100m,
                is_1b,
                1 if track_data.get("is_african", False) else 0,
                track_data.get("spotify_url", f"https://open.spotify.com/track/{track_data['id']}"),
                now_ts
            ))
            conn.commit()

    def upsert_tracks_batch(self, tracks_list: List[Dict[str, Any]]) -> int:
        """Batch inserts or updates songs in the database in a single transaction."""
        if not tracks_list:
            return 0
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = []
        for t in tracks_list:
            tot = t.get("total_streams", 0) or 0
            is_100m = 1 if tot >= 100_000_000 else 0
            is_1b = 1 if tot >= 1_000_000_000 else 0
            t_id = t.get("id") or f"{t.get('artist_id', 'trk')}_{abs(hash(t.get('title', '')))}"
            records.append((
                t_id,
                t.get("artist_id"),
                t.get("artist_name"),
                t["title"],
                tot,
                t.get("daily_streams", 0) or 0,
                1 if t.get("is_lead", True) else 0,
                is_100m,
                is_1b,
                1 if t.get("is_african", False) else 0,
                t.get("spotify_url", f"https://open.spotify.com/track/{t_id}"),
                now_ts
            ))

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO tracks (
                    id, artist_id, artist_name, title, total_streams, daily_streams,
                    is_lead, is_over_100m, is_over_1b, is_african, spotify_url, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    artist_id = excluded.artist_id,
                    artist_name = excluded.artist_name,
                    title = excluded.title,
                    total_streams = excluded.total_streams,
                    daily_streams = excluded.daily_streams,
                    is_lead = excluded.is_lead,
                    is_over_100m = excluded.is_over_100m,
                    is_over_1b = excluded.is_over_1b,
                    is_african = excluded.is_african,
                    spotify_url = excluded.spotify_url,
                    updated_at = excluded.updated_at
            """, records)
            conn.commit()
        return len(records)

    def reconcile_track_counts(self) -> Dict[str, Any]:
        """
        Reconciles artists.tracks_count, tracks_over_100m, and tracks_over_1b against the actual tracks in database.
        Returns a summary report of updated artists and changes.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Find artists whose tracks_count differs from actual count in tracks table
            cursor.execute("""
                SELECT 
                    a.id, 
                    a.name, 
                    a.tracks_count as old_count,
                    COUNT(t.id) as new_count,
                    SUM(CASE WHEN t.total_streams >= 100000000 THEN 1 ELSE 0 END) as new_100m,
                    SUM(CASE WHEN t.total_streams >= 1000000000 THEN 1 ELSE 0 END) as new_1b
                FROM artists a
                JOIN tracks t ON t.artist_id = a.id
                GROUP BY a.id
                HAVING a.tracks_count != COUNT(t.id) 
                   OR a.tracks_over_100m != SUM(CASE WHEN t.total_streams >= 100000000 THEN 1 ELSE 0 END)
                   OR a.tracks_over_1b != SUM(CASE WHEN t.total_streams >= 1000000000 THEN 1 ELSE 0 END)
            """)
            diff_rows = cursor.fetchall()

            # Execute batch update
            cursor.execute("""
                UPDATE artists
                SET 
                    tracks_count = (
                        SELECT COUNT(*) FROM tracks WHERE tracks.artist_id = artists.id
                    ),
                    tracks_over_100m = (
                        SELECT COUNT(*) FROM tracks WHERE tracks.artist_id = artists.id AND tracks.total_streams >= 100000000
                    ),
                    tracks_over_1b = (
                        SELECT COUNT(*) FROM tracks WHERE tracks.artist_id = artists.id AND tracks.total_streams >= 1000000000
                    ),
                    updated_at = datetime('now')
                WHERE id IN (
                    SELECT DISTINCT artist_id FROM tracks WHERE artist_id IS NOT NULL AND artist_id != ''
                )
            """)
            conn.commit()

            changes = []
            for r in diff_rows:
                changes.append({
                    "artist_id": r["id"],
                    "artist_name": r["name"],
                    "old_count": r["old_count"],
                    "new_count": r["new_count"],
                    "tracks_100m": r["new_100m"],
                    "tracks_1b": r["new_1b"]
                })

            return {
                "updated_artists_count": len(diff_rows),
                "changes": changes,
                "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat()
            }

    def get_tracks(
        self,
        is_over_100m: Optional[bool] = None,
        is_over_1b: Optional[bool] = None,
        is_african: Optional[bool] = None,
        artist_id: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Queries tracks from database with full filtering."""
        query = "SELECT * FROM tracks WHERE 1=1"
        params: List[Any] = []

        if is_over_100m is not None:
            query += " AND is_over_100m = ?"
            params.append(1 if is_over_100m else 0)

        if is_over_1b is not None:
            query += " AND is_over_1b = ?"
            params.append(1 if is_over_1b else 0)

        if is_african is not None:
            query += " AND is_african = ?"
            params.append(1 if is_african else 0)

        if artist_id:
            query += " AND artist_id = ?"
            params.append(artist_id)

        if search:
            query += " AND (title LIKE ? OR artist_name LIKE ?)"
            s_param = f"%{search}%"
            params.extend([s_param, s_param])

        query += " ORDER BY total_streams DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    # ==========================================================
    # Milestones & ChartMasters
    # ==========================================================
    def seed_milestones(self, milestones: List[Dict[str, Any]]):
        """Seeds verified historical milestone records if not already populated."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM historical_milestones")
            if cursor.fetchone()[0] == 0:
                records = [
                    (
                        m["milestone"],
                        m["artist"],
                        m.get("artist_id"),
                        m["track"],
                        m["year"],
                        m.get("category"),
                        m.get("badge"),
                        m.get("details"),
                    )
                    for m in milestones
                ]
                cursor.executemany("""
                    INSERT INTO historical_milestones (
                        milestone, artist, artist_id, track, year, category, badge, details
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, records)
                conn.commit()

    def get_milestones(self) -> List[Dict[str, Any]]:
        """Fetches all milestones from the database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM historical_milestones ORDER BY id ASC")
            return [dict(r) for r in cursor.fetchall()]

    def save_chartmasters_rankings(self, artists: List[ChartMastersArtist]):
        """Saves ChartMasters global artist rankings snapshot."""
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = [
            (
                a.rank, a.artist, a.total_streams, a.lead_streams, a.feat_streams,
                a.tracks_count, a.tracks_over_1b, a.tracks_over_100m,
                1 if a.is_african else 0, a.country, now_ts
            )
            for a in artists
        ]
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO chartmasters_rankings (
                    rank, artist, total_streams, lead_streams, feat_streams,
                    tracks_count, tracks_over_1b, tracks_over_100m, is_african, country, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(rank) DO UPDATE SET
                    artist = excluded.artist,
                    total_streams = excluded.total_streams,
                    lead_streams = excluded.lead_streams,
                    feat_streams = excluded.feat_streams,
                    tracks_count = excluded.tracks_count,
                    tracks_over_1b = excluded.tracks_over_1b,
                    tracks_over_100m = excluded.tracks_over_100m,
                    is_african = excluded.is_african,
                    country = excluded.country,
                    updated_at = excluded.updated_at
            """, records)
            conn.commit()

    # ==========================================================
    # Time-Series Snapshots & Logs
    # ==========================================================
    def save_chart_snapshot(self, chart: ChartResponse) -> int:
        """Saves a full chart response into the database."""
        now_ts = chart.updated_at or datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = []
        for e in chart.entries:
            records.append((
                now_ts,
                chart.chart_type,
                chart.country,
                e.rank,
                e.previous_rank,
                e.change,
                e.track_id,
                e.title,
                e.artist,
                e.artist_id,
                e.daily_streams,
                e.daily_streams_change,
                e.seven_day_streams,
                e.total_streams
            ))

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO chart_snapshots (
                    timestamp, chart_type, country, rank, previous_rank, change,
                    track_id, title, artist, artist_id,
                    daily_streams, daily_streams_change, seven_day_streams, total_streams
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, records)
            conn.commit()
            return len(records)

    def save_artists_snapshot(self, artists: List[ArtistStreamEntry]):
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = [
            (now_ts, a.artist_id, a.artist_name, "stream_leaderboard", a.rank, 0, a.total_streams, a.daily_streams)
            for a in artists
        ]
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO artist_snapshots (
                    timestamp, artist_id, artist_name, metric_type, rank,
                    monthly_listeners, total_streams, daily_streams
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, records)
            conn.commit()

    def save_listeners_snapshot(self, listeners: List[ListenerEntry]):
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        records = [
            (now_ts, l.artist_id, l.artist_name, "monthly_listeners", l.rank, l.monthly_listeners, 0, l.daily_change)
            for l in listeners
        ]
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO artist_snapshots (
                    timestamp, artist_id, artist_name, metric_type, rank,
                    monthly_listeners, total_streams, daily_streams
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, records)
            conn.commit()

    def log_sync(self, source: str, status: str, count: int = 0, message: str = ""):
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO sync_logs (timestamp, source, status, records_synced, message)
                VALUES (?, ?, ?, ?, ?)
            """, (now_ts, source, status, count, message))
            conn.commit()

    def get_track_history(self, track_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT timestamp, chart_type, country, rank, daily_streams, total_streams
                FROM chart_snapshots
                WHERE track_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (track_id, limit))
            return [dict(r) for r in cursor.fetchall()]

    # ==========================================================
    # Database Diagnostics & Statistics
    # ==========================================================
    def get_db_stats(self) -> Dict[str, Any]:
        """Returns comprehensive database status, table counts, and file size."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            def _count(table: str) -> int:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    return cursor.fetchone()[0]
                except Exception:
                    return 0

            artists_count = _count("artists")
            tracks_count = _count("tracks")
            tracks_100m = 0
            tracks_1b = 0
            try:
                cursor.execute("SELECT COUNT(*) FROM tracks WHERE is_over_100m = 1")
                tracks_100m = cursor.fetchone()[0]
                cursor.execute("SELECT COUNT(*) FROM tracks WHERE is_over_1b = 1")
                tracks_1b = cursor.fetchone()[0]
            except Exception:
                pass

            chart_snapshots_count = _count("chart_snapshots")
            artist_snapshots_count = _count("artist_snapshots")
            milestones_count = _count("historical_milestones")
            cm_rankings_count = _count("chartmasters_rankings")

            # Sum of streams in tracks table
            total_streams_tracked = 0
            try:
                cursor.execute("SELECT SUM(total_streams) FROM tracks")
                res = cursor.fetchone()[0]
                total_streams_tracked = int(res or 0)
            except Exception:
                pass

            # Check DB file size
            db_size_mb = 0.0
            if os.path.exists(self.db_path):
                db_size_mb = round(os.path.getsize(self.db_path) / (1024 * 1024), 2)

            # Last sync
            last_sync = None
            try:
                cursor.execute("SELECT timestamp, source, message FROM sync_logs ORDER BY id DESC LIMIT 1")
                r = cursor.fetchone()
                if r:
                    last_sync = dict(r)
            except Exception:
                pass

            return {
                "database_engine": "SQLite 3",
                "database_file": self.db_path,
                "database_size_mb": db_size_mb,
                "counts": {
                    "artists": artists_count,
                    "tracks": tracks_count,
                    "tracks_over_100m": tracks_100m,
                    "tracks_over_1b": tracks_1b,
                    "historical_milestones": milestones_count,
                    "chartmasters_rankings": cm_rankings_count,
                    "chart_snapshots": chart_snapshots_count,
                    "artist_snapshots": artist_snapshots_count,
                },
                "total_streams_tracked": total_streams_tracked,
                "last_sync": last_sync,
            }

    # ==========================================================
    # CSV Exports
    # ==========================================================
    def export_chart_to_csv_string(self, chart: ChartResponse) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Rank", "Change", "Title", "Artist", "Artist ID", "Track ID",
            "Days on Chart", "Peak Rank", "Peak Count", "Daily Streams",
            "Daily Diff", "7-Day Streams", "7-Day Diff", "Total Streams",
            "Spotify URL", "Artist URL"
        ])
        for e in chart.entries:
            writer.writerow([
                e.rank, e.change, e.title, e.artist, e.artist_id or "", e.track_id or "",
                e.days_on_chart, e.peak_rank, e.peak_count, e.daily_streams,
                e.daily_streams_change, e.seven_day_streams, e.seven_day_change, e.total_streams,
                e.spotify_url or "", e.spotify_artist_url or ""
            ])
        return output.getvalue()

    def export_artists_to_csv_string(self, artists: List[ArtistStreamEntry]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Rank", "Artist", "Artist ID", "Total Streams", "Daily Streams", "Tracks Count", "Lead Streams", "Feat Streams", "Solo Streams", "Spotify URL"])
        for a in artists:
            writer.writerow([
                a.rank, a.artist_name, a.artist_id or "", a.total_streams, a.daily_streams,
                a.tracks_count, a.lead_streams, a.feat_streams, a.solo_streams, a.spotify_url or ""
            ])
        return output.getvalue()

    def export_listeners_to_csv_string(self, listeners: List[ListenerEntry]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Rank", "Artist", "Artist ID", "Monthly Listeners", "Daily Change", "Peak Rank", "Peak Listeners", "Spotify URL"])
        for l in listeners:
            writer.writerow([
                l.rank, l.artist_name, l.artist_id or "", l.monthly_listeners, l.daily_change,
                l.peak_rank, l.peak_listeners, l.spotify_url or ""
            ])
        return output.getvalue()
