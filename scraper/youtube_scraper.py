"""
YouTube Data API v3 Scraper & Music Video Intelligence Engine.
Fetches:
1. Total music video count per artist (videoCount)
2. Total views across an artist's official YouTube channel (viewCount)
3. Total subscribers (subscriberCount)
4. Top music videos per artist (views, likes, comments, release date, milestone badges)
5. Track-level music video search and statistics
6. Head-to-head YouTube artist comparison (Videos, Views, Subscribers, Avg Views/Video)
7. Unified Cross-Platform Streaming Dominance (Spotify Streams + YouTube Views + Audiomack Plays + Boomplay Streams)
"""

import os
import json
import time
import requests
from pathlib import Path
from typing import List, Dict, Any, Optional
from scraper.config import BASE_DIR, YOUTUBE_API_KEY

CACHE_FILE = BASE_DIR / "data" / "youtube_cache.json"

# Curated high-precision mapping of verified channels for African icons and global giants
# Channel IDs allow 1-unit direct lookups and batching up to 50 channels per single API call.
VERIFIED_ARTIST_CHANNELS = {
    "burna boy": {
        "channel_id": "UCEzDdNqNkT-7rSfSGSr1hWg",
        "handle": "@BurnaBoy",
        "name": "Burna Boy",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afro-Fusion",
        "spotify_streams": 11220000000,
        "audiomack_plays": 2164155327,
        "boomplay_streams": 1200000000,
    },
    "wizkid": {
        "channel_id": "UCi7Cbr-F3zFQjwafFh5RWJA",
        "handle": "@StarBoyTV",
        "name": "Wizkid",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afrobeats",
        "spotify_streams": 11800000000,
        "audiomack_plays": 1135678688,
        "boomplay_streams": 720000000,
    },
    "davido": {
        "channel_id": "UCkBV3nBa0iRdxEGc4DUS3xA",
        "handle": "@davido",
        "name": "Davido",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afrobeats",
        "spotify_streams": 3850000000,
        "audiomack_plays": 1034228490,
        "boomplay_streams": 680000000,
    },
    "rema": {
        "channel_id": "UCHGF6zfD2gwLuke95X3CKFQ",
        "handle": "@heisrema",
        "name": "Rema",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afrorave / Afrobeats",
        "spotify_streams": 6870000000,
        "audiomack_plays": 970727262,
        "boomplay_streams": 520000000,
    },
    "asake": {
        "channel_id": "UCU9R50wyBPKpdbcIScAyZig",
        "handle": "@asakemusic",
        "name": "Asake",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afrobeats / Amapiano",
        "spotify_streams": 4640000000,
        "audiomack_plays": 2789034403,
        "boomplay_streams": 750000000,
    },
    "omah lay": {
        "channel_id": "UCSUVM9Ygr6AI5Eje5BnFhtw",
        "handle": "@OmahLay",
        "name": "Omah Lay",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afro-Depression",
        "spotify_streams": 3280000000,
        "audiomack_plays": 1470653155,
        "boomplay_streams": 650000000,
    },
    "kizz daniel": {
        "channel_id": "UCl_UN14ygi5c1dMjGbJl6XA",
        "handle": "@KizzDanielVEVO",
        "name": "Kizz Daniel",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afropop",
        "spotify_streams": 2150000000,
        "audiomack_plays": 1457842650,
        "boomplay_streams": 950000000,
    },
    "fireboy dml": {
        "channel_id": "UCvrQdOvBRW-ycBQ32o1BCQw",
        "handle": "@FireboyDML",
        "name": "Fireboy DML",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afro-Life",
        "spotify_streams": 2890000000,
        "audiomack_plays": 1119203115,
        "boomplay_streams": 850000000,
    },
    "tems": {
        "channel_id": "UCWfi5ELXGAe-DCA6cOP3aNw",
        "handle": "@temsbaby",
        "name": "Tems",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afrobeats / R&B",
        "spotify_streams": 3410000000,
        "audiomack_plays": 480000000,
        "boomplay_streams": 320000000,
    },
    "ckay": {
        "channel_id": "UC7l7-ClAn4QZlA_Qq5sTIdw",
        "handle": "@CKay",
        "name": "CKay",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Emo-Afrobeats",
        "spotify_streams": 3150000000,
        "audiomack_plays": 560000000,
        "boomplay_streams": 410000000,
    },
    "ayra starr": {
        "channel_id": "UCK7oVw_ftuBIwiipiBf7ogA",
        "handle": "@ayrastarrofficial",
        "name": "Ayra Starr",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Afropop",
        "spotify_streams": 2420000000,
        "audiomack_plays": 840000000,
        "boomplay_streams": 460000000,
    },
    "seyi vibez": {
        "channel_id": "UCelCus7IWSe0a1k-NZE9rYg",
        "handle": "@SeyiVibezVEVO",
        "name": "Seyi Vibez",
        "country": "Nigeria",
        "flag": "🇳🇬",
        "genre": "Street-Hop",
        "spotify_streams": 890000000,
        "audiomack_plays": 2779792430,
        "boomplay_streams": 450000000,
    },
    "tyla": {
        "channel_id": "UC8HOgNWipVorrlBH8oN2R-A",
        "handle": "@Tylaofficial",
        "name": "Tyla",
        "country": "South Africa",
        "flag": "🇿🇦",
        "genre": "Amapiano / Pop",
        "spotify_streams": 2720000000,
        "audiomack_plays": 390000000,
        "boomplay_streams": 220000000,
    },
    # Global Titans
    "taylor swift": {
        "channel_id": "UCqECaJ8Gagnn7YCbPEzWH6g",
        "handle": "@TaylorSwift",
        "name": "Taylor Swift",
        "country": "United States",
        "flag": "🇺🇸",
        "genre": "Pop",
        "spotify_streams": 95000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
    "the weeknd": {
        "channel_id": "UC0WP5P-ufpRfjbNrmOWwLBQ",
        "handle": "@TheWeeknd",
        "name": "The Weeknd",
        "country": "Canada",
        "flag": "🇨🇦",
        "genre": "R&B / Pop",
        "spotify_streams": 64000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
    "drake": {
        "channel_id": "UCByOQJjav0CUDwxCk-jVNRQ",
        "handle": "@drakeofficial",
        "name": "Drake",
        "country": "Canada",
        "flag": "🇨🇦",
        "genre": "Hip-Hop",
        "spotify_streams": 78000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
    "billie eilish": {
        "channel_id": "UCiGm_E4ZwYSHV3bcW1pnSeQ",
        "handle": "@billieeilish",
        "name": "Billie Eilish",
        "country": "United States",
        "flag": "🇺🇸",
        "genre": "Alt-Pop",
        "spotify_streams": 60000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
    "ed sheeran": {
        "channel_id": "UC0C-w0YjGpqDXGB8IHb662A",
        "handle": "@EdSheeran",
        "name": "Ed Sheeran",
        "country": "United Kingdom",
        "flag": "🇬🇧",
        "genre": "Pop",
        "spotify_streams": 52000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
    "justin bieber": {
        "channel_id": "UCIwFjwMjI0y7PDBVEO9-bkQ",
        "handle": "@JustinBieber",
        "name": "Justin Bieber",
        "country": "Canada",
        "flag": "🇨🇦",
        "genre": "Pop",
        "spotify_streams": 49000000000,
        "audiomack_plays": 0,
        "boomplay_streams": 0,
    },
}

class YouTubeMusicScraper:
    def __init__(self, api_key: Optional[str] = None, cache_ttl: int = 43200):
        self.api_key = api_key or YOUTUBE_API_KEY
        self.cache_ttl = cache_ttl  # 12 hours cache
        self.base_url = "https://www.googleapis.com/youtube/v3"
        self._cache: Dict[str, Any] = self._load_cache()

    def _load_cache(self) -> Dict[str, Any]:
        if CACHE_FILE.exists():
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_cache(self):
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2)
        except Exception:
            pass

    def _get_cache(self, key: str) -> Optional[Any]:
        entry = self._cache.get(key)
        if entry:
            if time.time() - entry.get("timestamp", 0) < self.cache_ttl:
                return entry.get("data")
        return None

    def _set_cache(self, key: str, data: Any):
        self._cache[key] = {
            "timestamp": time.time(),
            "data": data
        }
        self._save_cache()

    def normalize_artist_name(self, name: str) -> str:
        return name.strip().lower()

    def get_artist_channel_stats(self, artist_query: str) -> Dict[str, Any]:
        """
        Fetches official YouTube channel statistics:
        - Total music video count (videoCount)
        - Total views across all videos (viewCount)
        - Total subscribers (subscriberCount)
        - Thumbnail / avatar
        - Channel ID & handle
        """
        norm = self.normalize_artist_name(artist_query)
        cache_key = f"channel_{norm}"
        cached = self._get_cache(cache_key)
        # Only use cache if it has real video count and is not a dummy Topic channel
        if cached and cached.get("video_count", 0) > 0 and "- Topic" not in cached.get("channel_title", ""):
            return cached

        # Helper to verify channel is an official artist channel and not a 0-video Topic channel
        def is_valid_artist_channel(data: Optional[Dict[str, Any]]) -> bool:
            if not data:
                return False
            title = data.get("channel_title", "")
            if title.strip().endswith("- Topic") or " - Topic" in title:
                return False
            return data.get("video_count", 0) > 0

        # Check curated mapping first
        channel_info = VERIFIED_ARTIST_CHANNELS.get(norm)
        channel_id = channel_info["channel_id"] if channel_info else None
        handle = channel_info.get("handle") if channel_info else None

        channel_data = None
        # 1. Try by curated channel_id
        if channel_id:
            fetched = self._fetch_channel_by_id(channel_id)
            if is_valid_artist_channel(fetched):
                channel_data = fetched

        # 2. Try by handle if available
        if not channel_data and handle:
            fetched = self._fetch_channel_by_handle(handle)
            if is_valid_artist_channel(fetched):
                channel_data = fetched

        # 3. Fallback: Search YouTube for artist official channel (filtering out - Topic channels)
        if not channel_data:
            searched_id = self._search_channel_id(artist_query)
            if searched_id:
                fetched = self._fetch_channel_by_id(searched_id)
                if is_valid_artist_channel(fetched):
                    channel_data = fetched

        # 4. Fallback: Try direct handle @{ArtistName}
        if not channel_data:
            direct_handle = f"@{norm.replace(' ', '')}"
            fetched = self._fetch_channel_by_handle(direct_handle)
            if is_valid_artist_channel(fetched):
                channel_data = fetched

        # 5. Last resort: if still no valid channel, accept whatever channel was found or construct placeholder
        if not channel_data:
            if channel_id:
                channel_data = self._fetch_channel_by_id(channel_id)

        if not channel_data:
            # Fallback mock data if API key quota exceeded or artist not found
            channel_data = {
                "artist_name": artist_query.title(),
                "channel_title": f"{artist_query.title()} Official",
                "channel_id": channel_id or "unknown",
                "handle": f"@{norm.replace(' ', '')}",
                "video_count": 0,
                "view_count": 0,
                "subscriber_count": 0,
                "avatar_url": "",
                "description": "Artist channel details currently unavailable.",
                "published_at": "",
                "country": channel_info.get("country", "") if channel_info else "",
                "flag": channel_info.get("flag", "🎵") if channel_info else "🎵",
                "youtube_url": f"https://www.youtube.com/results?search_query={requests.utils.quote(artist_query)}",
                "avg_views_per_video": 0,
            }

        self._set_cache(cache_key, channel_data)
        return channel_data

    def _fetch_channel_by_id(self, channel_id: str) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/channels"
        params = {
            "part": "snippet,statistics,contentDetails",
            "id": channel_id,
            "key": self.api_key
        }
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                items = r.json().get("items", [])
                if items:
                    return self._parse_channel_item(items[0])
        except Exception:
            pass
        return None

    def _fetch_channel_by_handle(self, handle: str) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/channels"
        params = {
            "part": "snippet,statistics,contentDetails",
            "forHandle": handle,
            "key": self.api_key
        }
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                items = r.json().get("items", [])
                if items:
                    return self._parse_channel_item(items[0])
        except Exception:
            pass
        return None

    def _search_channel_id(self, query: str) -> Optional[str]:
        url = f"{self.base_url}/search"
        params = {
            "part": "snippet",
            "type": "channel",
            "q": f"{query} official channel",
            "maxResults": 5,
            "key": self.api_key
        }
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                items = r.json().get("items", [])
                # First pass: pick first channel that does NOT have "Topic" in the title
                for item in items:
                    title = item.get("snippet", {}).get("title", "")
                    if "Topic" not in title and "- Topic" not in title:
                        c_id = item.get("id", {}).get("channelId")
                        if c_id:
                            return c_id
                # Second pass fallback
                if items:
                    return items[0].get("id", {}).get("channelId")
        except Exception:
            pass
        return None

    def _parse_channel_item(self, item: Dict[str, Any]) -> Dict[str, Any]:
        stats = item.get("statistics", {})
        snippet = item.get("snippet", {})
        vid_count = int(stats.get("videoCount", 0))
        view_count = int(stats.get("viewCount", 0))
        sub_count = int(stats.get("subscriberCount", 0))
        channel_id = item.get("id", "")
        avg_views = int(view_count / max(1, vid_count)) if vid_count > 0 else 0

        thumbs = snippet.get("thumbnails", {})
        avatar_url = (
            thumbs.get("high", {}).get("url") or
            thumbs.get("medium", {}).get("url") or
            thumbs.get("default", {}).get("url", "")
        )

        return {
            "artist_name": snippet.get("title", ""),
            "channel_title": snippet.get("title", ""),
            "channel_id": channel_id,
            "handle": snippet.get("customUrl", ""),
            "video_count": vid_count,
            "view_count": view_count,
            "subscriber_count": sub_count,
            "avatar_url": avatar_url,
            "description": snippet.get("description", ""),
            "published_at": snippet.get("publishedAt", ""),
            "country": snippet.get("country", ""),
            "youtube_url": f"https://www.youtube.com/channel/{channel_id}",
            "avg_views_per_video": avg_views,
            "uploads_playlist_id": item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", "")
        }

    def get_artist_top_videos(self, artist_query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Fetches the artist's highest-viewed official music videos with exact metrics:
        views, likes, comments, milestone badges, and thumbnails.
        """
        norm = self.normalize_artist_name(artist_query)
        cache_key = f"videos_{norm}_{max_results}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        # Check channel info
        channel = self.get_artist_channel_stats(artist_query)
        channel_id = channel.get("channel_id")

        video_ids = []
        # Strategy A: Channel-filtered search ordered by viewCount (high accuracy)
        if channel_id and channel_id != "unknown":
            video_ids = self._search_videos_by_channel(channel_id, max_results)

        # Strategy B: General query search if channel search returned nothing
        if not video_ids:
            video_ids = self._search_videos_by_query(f"{artist_query} official music video", max_results)

        if not video_ids:
            return []

        # Batch fetch video statistics (1 API call)
        videos = self._fetch_videos_by_ids(video_ids)
        # Sort descending by view count
        videos.sort(key=lambda x: x["view_count"], reverse=True)

        self._set_cache(cache_key, videos)
        return videos

    def _search_videos_by_channel(self, channel_id: str, limit: int) -> List[str]:
        url = f"{self.base_url}/search"
        params = {
            "part": "snippet",
            "channelId": channel_id,
            "type": "video",
            "order": "viewCount",
            "maxResults": limit,
            "key": self.api_key
        }
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                items = r.json().get("items", [])
                return [it["id"]["videoId"] for it in items if "videoId" in it.get("id", {})]
        except Exception:
            pass
        return []

    def _search_videos_by_query(self, query: str, limit: int, order: str = "relevance") -> List[str]:
        url = f"{self.base_url}/search"
        params = {
            "part": "snippet",
            "type": "video",
            "order": order,
            "q": query,
            "maxResults": limit,
            "key": self.api_key
        }
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                items = r.json().get("items", [])
                return [it["id"]["videoId"] for it in items if "videoId" in it.get("id", {})]
        except Exception:
            pass
        return []

    def _fetch_videos_by_ids(self, video_ids: List[str]) -> List[Dict[str, Any]]:
        if not video_ids:
            return []
        url = f"{self.base_url}/videos"
        params = {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(video_ids),
            "key": self.api_key
        }
        results = []
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                for item in r.json().get("items", []):
                    stats = item.get("statistics", {})
                    snippet = item.get("snippet", {})
                    vid_id = item.get("id", "")
                    views = int(stats.get("viewCount", 0))
                    likes = int(stats.get("likeCount", 0)) if "likeCount" in stats else None
                    comments = int(stats.get("commentCount", 0)) if "commentCount" in stats else None

                    badge = self._compute_milestone_badge(views)
                    thumbs = snippet.get("thumbnails", {})
                    thumb_url = (
                        thumbs.get("maxres", {}).get("url") or
                        thumbs.get("high", {}).get("url") or
                        thumbs.get("medium", {}).get("url") or
                        thumbs.get("default", {}).get("url", "")
                    )

                    results.append({
                        "video_id": vid_id,
                        "title": snippet.get("title", ""),
                        "channel_title": snippet.get("channelTitle", ""),
                        "channel_id": snippet.get("channelId", ""),
                        "published_at": snippet.get("publishedAt", ""),
                        "view_count": views,
                        "like_count": likes,
                        "comment_count": comments,
                        "thumbnail_url": thumb_url,
                        "youtube_url": f"https://www.youtube.com/watch?v={vid_id}",
                        "embed_url": f"https://www.youtube.com/embed/{vid_id}",
                        "milestone_badge": badge,
                    })
        except Exception:
            pass
        return results

    def _compute_milestone_badge(self, views: int) -> str:
        if views >= 1_000_000_000:
            return "💎 1 Billion+ Club"
        elif views >= 500_000_000:
            return "🔥 500M+ Views"
        elif views >= 100_000_000:
            return "🚀 100M+ Views"
        elif views >= 50_000_000:
            return "⚡ 50M+ Views"
        elif views >= 10_000_000:
            return "🌟 10M+ Views"
        return "✨ Rising Video"

    def get_music_video_by_title(self, song_title: str, artist_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Searches for a specific song's official music video and returns real-time stats.
        """
        q = f"{artist_name} {song_title} official music video" if artist_name else f"{song_title} official music video"
        norm = self.normalize_artist_name(q)
        cache_key = f"track_video_{norm}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        video_ids = self._search_videos_by_query(q, limit=1)
        if video_ids:
            videos = self._fetch_videos_by_ids(video_ids)
            if videos:
                res = videos[0]
                self._set_cache(cache_key, res)
                return res
        return None

    def compare_artists_youtube(self, artist1: str, artist2: str) -> Dict[str, Any]:
        """
        Head-to-head YouTube battle:
        - Total videos (music video catalog count)
        - Total views
        - Subscribers
        - Top music video
        - Average views per video
        """
        a1_stats = self.get_artist_channel_stats(artist1)
        a2_stats = self.get_artist_channel_stats(artist2)

        a1_videos = self.get_artist_top_videos(artist1, max_results=3)
        a2_videos = self.get_artist_top_videos(artist2, max_results=3)

        v_diff = a1_stats["view_count"] - a2_stats["view_count"]
        vid_diff = a1_stats["video_count"] - a2_stats["video_count"]
        sub_diff = a1_stats["subscriber_count"] - a2_stats["subscriber_count"]

        return {
            "artist1": {
                **a1_stats,
                "top_videos": a1_videos
            },
            "artist2": {
                **a2_stats,
                "top_videos": a2_videos
            },
            "deltas": {
                "view_difference": abs(v_diff),
                "view_leader": a1_stats["artist_name"] if v_diff > 0 else a2_stats["artist_name"],
                "video_difference": abs(vid_diff),
                "video_leader": a1_stats["artist_name"] if vid_diff > 0 else a2_stats["artist_name"],
                "sub_difference": abs(sub_diff),
                "sub_leader": a1_stats["artist_name"] if sub_diff > 0 else a2_stats["artist_name"],
            }
        }

    def get_african_youtube_leaderboard(self) -> List[Dict[str, Any]]:
        """
        Fetches live channel statistics for all African superstars in one single batch.
        """
        cache_key = "african_youtube_leaderboard"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        # Gather African artists from catalog
        african_items = [
            (k, v) for k, v in VERIFIED_ARTIST_CHANNELS.items()
            if v.get("country") in ("Nigeria", "Ghana", "South Africa")
        ]
        channel_ids = [v["channel_id"] for _, v in african_items]

        # Single batch query to YouTube API (1 unit quota!)
        url = f"{self.base_url}/channels"
        params = {
            "part": "snippet,statistics",
            "id": ",".join(channel_ids),
            "key": self.api_key
        }

        channel_map = {}
        try:
            r = requests.get(url, params=params, timeout=12)
            if r.status_code == 200:
                for item in r.json().get("items", []):
                    parsed = self._parse_channel_item(item)
                    channel_map[parsed["channel_id"]] = parsed
        except Exception:
            pass

        leaderboard = []
        for norm_key, meta in african_items:
            cid = meta["channel_id"]
            live_data = channel_map.get(cid)
            if live_data:
                item = {
                    "artist_name": meta["name"],
                    "handle": live_data.get("handle") or meta["handle"],
                    "country": meta["country"],
                    "flag": meta["flag"],
                    "genre": meta["genre"],
                    "video_count": live_data["video_count"],
                    "view_count": live_data["view_count"],
                    "subscriber_count": live_data["subscriber_count"],
                    "avg_views_per_video": live_data["avg_views_per_video"],
                    "avatar_url": live_data["avatar_url"],
                    "youtube_url": live_data["youtube_url"],
                    "channel_id": cid,
                }
            else:
                # Fallback to metadata
                item = {
                    "artist_name": meta["name"],
                    "handle": meta["handle"],
                    "country": meta["country"],
                    "flag": meta["flag"],
                    "genre": meta["genre"],
                    "video_count": 0,
                    "view_count": 0,
                    "subscriber_count": 0,
                    "avg_views_per_video": 0,
                    "avatar_url": "",
                    "youtube_url": f"https://www.youtube.com/channel/{cid}",
                    "channel_id": cid,
                }
            leaderboard.append(item)

        # Sort by total views descending
        leaderboard.sort(key=lambda x: x["view_count"], reverse=True)
        for idx, item in enumerate(leaderboard, start=1):
            item["rank"] = idx

        self._set_cache(cache_key, leaderboard)
        return leaderboard

    def get_unified_cross_platform_leaderboard(self) -> List[Dict[str, Any]]:
        """
        Combines 4 dominant platforms:
        - Spotify (All-time Streams)
        - YouTube (Official Channel Views)
        - Audiomack (All-time Plays)
        - Boomplay (Milestone Streams)
        Computes Total Unified Digital Streams/Views and market share.
        """
        cache_key = "unified_cross_platform_leaderboard"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        yt_leaders = self.get_african_youtube_leaderboard()
        yt_map = {self.normalize_artist_name(a["artist_name"]): a for a in yt_leaders}

        unified = []
        for norm_name, meta in VERIFIED_ARTIST_CHANNELS.items():
            if meta.get("country") not in ("Nigeria", "Ghana", "South Africa"):
                continue

            yt = yt_map.get(norm_name, {})
            yt_views = yt.get("view_count", 0)
            yt_videos = yt.get("video_count", 0)
            spotify_streams = meta.get("spotify_streams", 0)
            audiomack_plays = meta.get("audiomack_plays", 0)
            boomplay_streams = meta.get("boomplay_streams", 0)

            total_digital = spotify_streams + yt_views + audiomack_plays + boomplay_streams

            unified.append({
                "artist_name": meta["name"],
                "country": meta["country"],
                "flag": meta["flag"],
                "genre": meta["genre"],
                "video_count": yt_videos,
                "youtube_views": yt_views,
                "spotify_streams": spotify_streams,
                "audiomack_plays": audiomack_plays,
                "boomplay_streams": boomplay_streams,
                "total_combined_digital": total_digital,
                "youtube_share_pct": round((yt_views / max(1, total_digital)) * 100, 1),
                "spotify_share_pct": round((spotify_streams / max(1, total_digital)) * 100, 1),
                "audiomack_share_pct": round((audiomack_plays / max(1, total_digital)) * 100, 1),
                "boomplay_share_pct": round((boomplay_streams / max(1, total_digital)) * 100, 1),
                "avatar_url": yt.get("avatar_url", ""),
                "youtube_url": yt.get("youtube_url", ""),
            })

        unified.sort(key=lambda x: x["total_combined_digital"], reverse=True)
        for rank, item in enumerate(unified, start=1):
            item["rank"] = rank

        self._set_cache(cache_key, unified)
        return unified
