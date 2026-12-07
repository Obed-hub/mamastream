"""
Universal Search & Auto-Ingestion Engine for mama.stream.
Comprehensive multi-entity discovery across:
1. Music Artists (Local SQLite + Live Spotify + Kworb/YouTube streams + Auto-Ingest)
2. Music Albums (Verified All-Time Cache + Local SQLite + Live Spotify Albums + Auto-Ingest)
3. Tracks / Songs (Local SQLite + Live Spotify Tracks)
4. Official Music Videos & Channels (YouTube Music API & Cross-Platform intelligence)
"""

import re
import logging
from typing import Dict, Any, List, Optional
from scraper.storage import StorageEngine
from scraper.spotify_scraper import SpotifyScraper
from scraper.kworb_scraper import KworbScraper
from scraper.youtube_scraper import YouTubeMusicScraper
from scraper.audiomack_scraper import AudiomackScraper
from scraper.african_music import ARTISTS_CATALOG, AfricanMusicEngine

logger = logging.getLogger(__name__)


class UniversalSearchEngine:
    def __init__(
        self,
        storage: Optional[StorageEngine] = None,
        spotify: Optional[SpotifyScraper] = None,
        kworb: Optional[KworbScraper] = None,
        youtube: Optional[YouTubeMusicScraper] = None,
        audiomack: Optional[AudiomackScraper] = None,
    ):
        self.storage = storage or StorageEngine()
        self.spotify = spotify or SpotifyScraper()
        self.kworb = kworb or KworbScraper()
        self.youtube = youtube or YouTubeMusicScraper()
        self.audiomack = audiomack or AudiomackScraper()
        self.african_countries = AfricanMusicEngine.AFRICAN_COUNTRIES

        # Build fast lookup map for curated African artists
        self.african_names = {a["name"].lower(): a for a in ARTISTS_CATALOG}
        self.african_ids = {a["id"]: a for a in ARTISTS_CATALOG}

    def search_and_ingest(self, query: str, limit: int = 20) -> Dict[str, Any]:
        """
        Universal Search & Auto-Ingestion:
        1. Fast local SQLite search across Artists, Albums, and Tracks.
        2. Live Spotify search for Artists, Albums, and Tracks.
        3. YouTube Music search for official videos and channels.
        4. Auto-ingest newly found artists and albums into SQLite.
        5. Returns structured categorized results and a unified ranked feed.
        """
        clean_q = query.strip()
        if not clean_q:
            return {
                "query": "",
                "total": 0,
                "artists": [],
                "albums": [],
                "tracks": [],
                "videos": [],
                "items": [],
                "newly_ingested": 0
            }

        newly_ingested = 0

        # ==========================================================
        # 1. ALBUMS SEARCH (Local DB + Cache + Live Spotify)
        # ==========================================================
        matched_albums: List[Dict[str, Any]] = []
        seen_album_titles = set()

        # Local SQLite Albums
        try:
            local_albs = self.storage.get_albums(search=clean_q, limit=limit)
            for alb in local_albs:
                t_low = alb["title"].strip().lower()
                if t_low not in seen_album_titles:
                    seen_album_titles.add(t_low)
                    matched_albums.append({
                        "id": alb["id"],
                        "type": "album",
                        "title": alb["title"],
                        "artist": alb.get("artist_name", "Unknown Artist"),
                        "artist_name": alb.get("artist_name", "Unknown Artist"),
                        "artist_id": alb.get("artist_id"),
                        "release_year": alb.get("release_year"),
                        "total_streams": alb.get("total_streams", 0),
                        "total_streams_formatted": f"{alb.get('total_streams', 0):,}",
                        "track_count": alb.get("track_count", 0),
                        "cover_url": alb.get("cover_url", ""),
                        "spotify_url": alb.get("spotify_url", ""),
                        "badge": alb.get("badge") or "💿 Studio Album",
                        "is_african": bool(alb.get("is_african")),
                        "source": "database"
                    })
        except Exception as e:
            logger.warning(f"Local album search failed: {e}")

        # Live Spotify Albums Search
        try:
            sp_alb_res = self.spotify.search(clean_q, search_type="album", limit=6)
            sp_albums = sp_alb_res.get("albums", [])
            for sp_a in sp_albums:
                t_low = sp_a.get("name", "").strip().lower()
                if t_low and t_low not in seen_album_titles:
                    seen_album_titles.add(t_low)
                    # Estimate streams or default
                    alb_rec = {
                        "id": sp_a.get("id"),
                        "type": "album",
                        "title": sp_a.get("name") or sp_a.get("title"),
                        "artist": sp_a.get("artist_name", "Unknown Artist"),
                        "artist_name": sp_a.get("artist_name", "Unknown Artist"),
                        "artist_id": sp_a.get("artist_id"),
                        "release_year": int(sp_a.get("release_year") or 0) if str(sp_a.get("release_year", "")).isdigit() else None,
                        "total_streams": 0,
                        "total_streams_formatted": "0",
                        "track_count": sp_a.get("total_tracks", 0),
                        "cover_url": sp_a.get("cover_url", ""),
                        "spotify_url": sp_a.get("spotify_url", ""),
                        "badge": "💿 Official Spotify Album",
                        "is_african": bool(local_a and local_a.get("is_african")),
                        "source": "live_spotify"
                    }
                    matched_albums.append(alb_rec)
                    # Auto-persist into SQLite
                    try:
                        self.storage.upsert_album(alb_rec)
                        newly_ingested += 1
                    except Exception:
                        pass
        except Exception as e:
            logger.warning(f"Live Spotify album search failed for '{clean_q}': {e}")

        # Sort albums: highest streams first
        matched_albums.sort(key=lambda x: x.get("total_streams", 0), reverse=True)

        # ==========================================================
        # 2. ARTISTS SEARCH (Local DB + Live Spotify + Auto-Ingest)
        # ==========================================================
        matched_artists: List[Dict[str, Any]] = []
        seen_artist_ids = set()

        # Local SQLite Artists
        try:
            local_arts = self.storage.get_artists(search=clean_q, limit=limit)
            for a in local_arts:
                seen_artist_ids.add(a["id"])
                matched_artists.append({
                    "id": a["id"],
                    "type": "artist",
                    "name": a["name"],
                    "subtitle": "Artist",
                    "country": a.get("country"),
                    "flag": a.get("flag") or ("🌍" if a.get("is_african") else "🎵"),
                    "genre": a.get("genre") or "Artist",
                    "image_url": a.get("image_url") or f"/api/spotify/image?id={a['id']}",
                    "total_streams": a.get("total_streams", 0),
                    "daily_streams": a.get("daily_streams", 0),
                    "songs_over_100m": a.get("tracks_over_100m", 0),
                    "is_african": bool(a.get("is_african")),
                    "source": "database",
                    "spotify_url": a.get("spotify_url") or f"https://open.spotify.com/artist/{a['id']}"
                })
        except Exception as e:
            logger.warning(f"Local artist search failed: {e}")

        # Live Spotify Artists if few results
        if len(matched_artists) < 4:
            try:
                sp_art_res = self.spotify.search(clean_q, search_type="artist", limit=6)
                sp_artists = sp_art_res.get("artists", [])
                for sa in sp_artists:
                    sp_id = sa.get("id")
                    if not sp_id or sp_id in seen_artist_ids:
                        continue

                    name = sa.get("name", clean_q)
                    image_url = sa.get("image_url", "")
                    sp_url = sa.get("spotify_url", f"https://open.spotify.com/artist/{sp_id}")

                    total_streams = 0
                    daily_streams = 0
                    tracks_count = 0
                    tracks_100m = 0
                    is_african = False
                    country = None
                    flag = None
                    genre = None

                    # Check curated African map
                    if sp_id in self.african_ids:
                        cat = self.african_ids[sp_id]
                        is_african = True
                        country = cat.get("country")
                        flag = cat.get("flag")
                        genre = cat.get("genre")
                        total_streams = cat.get("total_streams", 0)
                    elif name.lower() in self.african_names:
                        cat = self.african_names[name.lower()]
                        is_african = True
                        country = cat.get("country")
                        flag = cat.get("flag")
                        genre = cat.get("genre")
                        total_streams = cat.get("total_streams", 0)

                    # Auto-ingest into SQLite
                    try:
                        artist_record = {
                            "id": sp_id,
                            "name": name,
                            "country": country,
                            "flag": flag or ("🌍" if is_african else "🎵"),
                            "genre": genre or "Artist",
                            "image_url": image_url or f"/api/spotify/image?id={sp_id}",
                            "total_streams": total_streams,
                            "daily_streams": daily_streams,
                            "monthly_listeners": 0,
                            "tracks_count": tracks_count,
                            "tracks_over_100m": tracks_100m,
                            "is_african": is_african,
                            "spotify_url": sp_url
                        }
                        self.storage.upsert_artist(artist_record)
                        newly_ingested += 1
                        seen_artist_ids.add(sp_id)

                        matched_artists.append({
                            "id": sp_id,
                            "type": "artist",
                            "name": name,
                            "subtitle": "Artist",
                            "country": country,
                            "flag": flag or ("🌍" if is_african else "🎵"),
                            "genre": genre or "Artist",
                            "image_url": image_url or f"/api/spotify/image?id={sp_id}",
                            "total_streams": total_streams,
                            "daily_streams": daily_streams,
                            "songs_over_100m": tracks_100m,
                            "is_african": is_african,
                            "source": "live_ingested",
                            "spotify_url": sp_url
                        })
                    except Exception as exc:
                        logger.warning(f"Auto-ingestion failed for {name}: {exc}")
            except Exception as e:
                logger.warning(f"Live Spotify artist search failed for '{clean_q}': {e}")

        # Deduplicate artists by normalized name (preferring verified, highest streams, or official avatar)
        deduped_artists: List[Dict[str, Any]] = []
        seen_norm_names: Dict[str, Dict[str, Any]] = {}
        for a in matched_artists:
            norm_name = re.sub(r'[^a-z0-9]', '', (a.get("name") or "").lower())
            if not norm_name:
                deduped_artists.append(a)
                continue
            if norm_name not in seen_norm_names:
                seen_norm_names[norm_name] = a
                deduped_artists.append(a)
            else:
                existing = seen_norm_names[norm_name]
                curr_score = (a.get("total_streams", 0) * 10) + (1000 if not (a.get("image_url") or "").startswith("/api/spotify/image") else 0)
                exist_score = (existing.get("total_streams", 0) * 10) + (1000 if not (existing.get("image_url") or "").startswith("/api/spotify/image") else 0)
                if curr_score > exist_score:
                    idx = deduped_artists.index(existing)
                    deduped_artists[idx] = a
                    seen_norm_names[norm_name] = a

        matched_artists = deduped_artists
        # Sort artists by total streams
        matched_artists.sort(key=lambda x: x.get("total_streams", 0), reverse=True)

        # ==========================================================
        # 3. TRACKS SEARCH (Local DB + Live Spotify)
        # ==========================================================
        matched_tracks: List[Dict[str, Any]] = []
        seen_track_ids = set()

        # Local SQLite Tracks
        try:
            local_trks = self.storage.get_tracks(search=clean_q, limit=8)
            for t in local_trks:
                seen_track_ids.add(t["id"])
                matched_tracks.append({
                    "id": t["id"],
                    "type": "track",
                    "title": t["title"],
                    "artist_name": t.get("artist_name", "Unknown Artist"),
                    "artist_id": t.get("artist_id"),
                    "total_streams": t.get("total_streams", 0),
                    "daily_streams": t.get("daily_streams", 0),
                    "is_african": bool(t.get("is_african")),
                    "spotify_url": t.get("spotify_url", ""),
                    "source": "database"
                })
        except Exception as e:
            logger.warning(f"Local track search failed: {e}")

        # Live Spotify Tracks if few
        if len(matched_tracks) < 4:
            try:
                sp_trk_res = self.spotify.search(clean_q, search_type="track", limit=6)
                for st in sp_trk_res.get("tracks", []):
                    st_id = st.get("id")
                    if st_id and st_id not in seen_track_ids:
                        seen_track_ids.add(st_id)
                        matched_tracks.append({
                            "id": st_id,
                            "type": "track",
                            "title": st.get("name") or st.get("title"),
                            "artist_name": st.get("artist_names") or st.get("artist_name", "Unknown Artist"),
                            "artist_id": st.get("artist_id"),
                            "total_streams": 0,
                            "daily_streams": 0,
                            "is_african": False,
                            "spotify_url": st.get("spotify_url", f"https://open.spotify.com/track/{st_id}"),
                            "cover_url": st.get("cover_url", ""),
                            "source": "live_spotify"
                        })
            except Exception as e:
                logger.warning(f"Live Spotify track search failed: {e}")

        # ==========================================================
        # 4. YOUTUBE MUSIC VIDEOS & OTHERS (Cache-First + Fast Live)
        # ==========================================================
        matched_videos: List[Dict[str, Any]] = []
        try:
            # 1. Check in-memory verified artist channels & cached videos
            from scraper.youtube_scraper import VERIFIED_ARTIST_CHANNELS
            q_norm = clean_q.lower().strip()
            
            # Direct channel or artist match
            for art_k, cinfo in VERIFIED_ARTIST_CHANNELS.items():
                if art_k in q_norm or q_norm in art_k:
                    matched_videos.append({
                        "id": f"yt_ch_{cinfo.get('channel_id')}",
                        "type": "video_channel",
                        "title": f"{cinfo.get('name')} Official Channel",
                        "channel_title": cinfo.get("name"),
                        "view_count": 0,
                        "views_formatted": "Multi-Billion Views",
                        "thumbnail_url": f"/api/spotify/image?id={cinfo.get('name')}",
                        "video_url": f"https://www.youtube.com/channel/{cinfo.get('channel_id')}",
                        "badge": "🔴 OFFICIAL YOUTUBE CHANNEL"
                    })
                    break

            # Fast live lookup only if API key is provided, with tight timeout
            if hasattr(self.youtube, "api_key") and self.youtube.api_key:
                try:
                    mv = self.youtube.get_music_video_by_title(clean_q)
                    if mv:
                        matched_videos.append({
                            "id": mv.get("video_id") or "yt_mv_1",
                            "type": "video",
                            "title": mv.get("title", clean_q),
                            "channel_title": mv.get("channel_title", ""),
                            "view_count": mv.get("view_count", 0),
                            "views_formatted": f"{mv.get('view_count', 0):,}",
                            "published_at": mv.get("published_at", ""),
                            "thumbnail_url": mv.get("thumbnail_url", ""),
                            "video_url": mv.get("video_url", f"https://www.youtube.com/results?search_query={clean_q}"),
                            "badge": "🔴 OFFICIAL MUSIC VIDEO"
                        })
                except Exception:
                    pass
            
            # If no video found yet, provide verified search hub
            if not matched_videos:
                matched_videos.append({
                    "id": f"yt_search_{abs(hash(clean_q)) % 100000}",
                    "type": "video",
                    "title": f'Watch "{clean_q}" on YouTube Music',
                    "channel_title": "YouTube Official",
                    "view_count": 0,
                    "views_formatted": "Live Stream",
                    "thumbnail_url": "https://www.youtube.com/img/desktop/yt_1200.png",
                    "video_url": f"https://www.youtube.com/results?search_query={clean_q}+official+video",
                    "badge": "🔴 YOUTUBE MUSIC HUB"
                })
        except Exception as e:
            logger.warning(f"YouTube search error for '{clean_q}': {e}")

        # Unified Items list for easy consumption
        unified_items: List[Dict[str, Any]] = []
        unified_items.extend(matched_albums)
        unified_items.extend(matched_artists)
        unified_items.extend(matched_tracks)
        unified_items.extend(matched_videos)

        return {
            "query": clean_q,
            "total": len(unified_items),
            "total_artists": len(matched_artists),
            "total_albums": len(matched_albums),
            "total_tracks": len(matched_tracks),
            "total_videos": len(matched_videos),
            "albums": matched_albums,
            "artists": matched_artists,
            "tracks": matched_tracks,
            "videos": matched_videos,
            "items": unified_items,
            "newly_ingested": newly_ingested
        }
