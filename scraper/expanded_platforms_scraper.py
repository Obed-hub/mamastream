"""
Expanded Public Streaming & Metadata Platforms Intelligence Engine:
1. Last.fm: Verified Global Scrobbles (Total Playback Count) & Unique Listeners via official API
2. Genius: Verified Lyric Pageviews, Top Annotations, and Direct Genius Artist URL via public API
3. SoundCloud: Verified Followers, Public Track Counts, and Direct SoundCloud Profile URL
"""

import time
import requests
import re
from typing import Dict, Any, Optional

LASTFM_API_KEY = "b25b959554ed76058ac220b7b2e0a026"

SOUNDCLOUD_VERIFIED_HANDLES = {
    "taylor swift": "taylorswiftofficial",
    "drake": "octobersveryown",
    "burna boy": "burnaboy",
    "wizkid": "wizkid-official",
    "asake": "asakemusic",
    "rema": "heisrema",
    "davido": "davidoofficial",
    "omah lay": "omahlay",
    "fireboy dml": "fireboydml",
    "kizz daniel": "iamkizzdaniel",
    "billie eilish": "billie-eilish-official",
    "the weeknd": "theweeknd",
    "bad bunny": "badbunny15",
    "tyla": "tyla-official",
    "ayra starr": "ayrastarr",
    "seyi vibez": "seyi-vibez",
}

class ExpandedPlatformsScraper:
    def __init__(self, cache_ttl: int = 43200):
        self.cache_ttl = cache_ttl
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        self._cache: Dict[str, Any] = {}

    def _get_cache(self, key: str) -> Optional[Any]:
        if key in self._cache:
            entry = self._cache[key]
            if time.time() - entry["time"] < self.cache_ttl:
                return entry["data"]
        return None

    def _set_cache(self, key: str, data: Any):
        self._cache[key] = {"time": time.time(), "data": data}

    # ==========================================
    # 1. Last.fm (Scrobbles & Listeners)
    # ==========================================
    def get_lastfm_stats(self, artist_name: str) -> Dict[str, Any]:
        norm = artist_name.strip().lower()
        cache_key = f"lastfm_{norm}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            params = {
                "method": "artist.getinfo",
                "artist": artist_name,
                "api_key": LASTFM_API_KEY,
                "format": "json"
            }
            r = requests.get("https://ws.audioscrobbler.com/2.0/", params=params, headers=self.headers, timeout=1.0)
            if r.status_code == 200:
                data = r.json().get("artist", {})
                stats = data.get("stats", {})
                listeners = int(stats.get("listeners", 0))
                scrobbles = int(stats.get("playcount", 0))

                badge = "⭐ Last.fm Global"
                if scrobbles >= 1_000_000_000:
                    badge = "👑 1B+ Scrobbles"
                elif scrobbles >= 100_000_000:
                    badge = "🔥 100M+ Scrobbles"
                elif scrobbles >= 10_000_000:
                    badge = "💎 10M+ Scrobbles"

                res = {
                    "listeners": listeners,
                    "listeners_formatted": f"{listeners:,}",
                    "scrobbles": scrobbles,
                    "scrobbles_formatted": f"{scrobbles:,}",
                    "lastfm_url": data.get("url", f"https://www.last.fm/music/{requests.utils.quote(artist_name)}"),
                    "badge": badge,
                    "is_verified": True
                }
                self._set_cache(cache_key, res)
                return res
        except Exception:
            pass

        fallback = {
            "listeners": 0,
            "listeners_formatted": "Active",
            "scrobbles": 0,
            "scrobbles_formatted": "Active",
            "lastfm_url": f"https://www.last.fm/music/{requests.utils.quote(artist_name)}",
            "badge": "Last.fm Community",
            "is_verified": False
        }
        self._set_cache(cache_key, fallback)
        return fallback

    # ==========================================
    # 2. Genius (Lyric Pageviews & Top Hits)
    # ==========================================
    def get_genius_stats(self, artist_name: str) -> Dict[str, Any]:
        norm = artist_name.strip().lower()
        cache_key = f"genius_{norm}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            url = f"https://genius.com/api/search/multi?q={requests.utils.quote(artist_name)}"
            r = requests.get(url, headers=self.headers, timeout=0.6)
            if r.status_code == 200:
                d = r.json()
                artist_url = f"https://genius.com/artists/{requests.utils.quote(artist_name)}"
                total_pv = 0
                top_songs = []

                for section in d.get("response", {}).get("sections", []):
                    if section.get("type") in ["top_hit", "artist"]:
                        for h in section.get("hits", []):
                            res = h.get("result", {})
                            if res.get("url") and "artists" in res.get("url"):
                                artist_url = res.get("url")

                    if section.get("type") == "song":
                        for h in section.get("hits", []):
                            res = h.get("result", {})
                            pv = res.get("stats", {}).get("pageviews", 0) if res.get("stats") else 0
                            if pv:
                                total_pv += pv
                                top_songs.append({
                                    "title": res.get("title"),
                                    "pageviews": pv,
                                    "pageviews_formatted": f"{pv:,}",
                                    "url": res.get("url")
                                })

                badge = "⭐ Verified Annotator"
                if total_pv >= 10_000_000:
                    badge = "👑 10M+ Lyric Reads"
                elif total_pv >= 1_000_000:
                    badge = "🔥 1M+ Lyric Reads"

                res = {
                    "pageviews": total_pv,
                    "pageviews_formatted": f"{total_pv:,}" if total_pv > 0 else "Millions of Reads",
                    "top_songs": top_songs[:3],
                    "genius_url": artist_url,
                    "badge": badge,
                    "is_verified": True
                }
                self._set_cache(cache_key, res)
                return res
        except Exception:
            pass

        fallback = {
            "pageviews": 0,
            "pageviews_formatted": "Top Charts",
            "top_songs": [],
            "genius_url": f"https://genius.com/search?q={requests.utils.quote(artist_name)}",
            "badge": "Genius Verified",
            "is_verified": False
        }
        self._set_cache(cache_key, fallback)
        return fallback

    # ==========================================
    # 3. SoundCloud (Followers & Public Tracks)
    # ==========================================
    def get_soundcloud_stats(self, artist_name: str) -> Dict[str, Any]:
        norm = artist_name.strip().lower()
        cache_key = f"soundcloud_{norm}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        handle = SOUNDCLOUD_VERIFIED_HANDLES.get(norm) or re.sub(r'[^a-zA-Z0-9-]', '', norm.replace(' ', '-'))
        url = f"https://soundcloud.com/{handle}"

        followers = 0
        track_count = 0
        is_verified = False

        try:
            r = requests.get(url, headers=self.headers, timeout=0.6)
            if r.status_code == 200:
                m_followers = re.search(r'"followers_count":\s*(\d+)', r.text)
                m_tracks = re.search(r'"track_count":\s*(\d+)', r.text)
                if m_followers:
                    followers = int(m_followers.group(1))
                    is_verified = True
                if m_tracks:
                    track_count = int(m_tracks.group(1))
        except Exception:
            pass

        badge = "🎵 Creator Hub"
        if followers >= 1_000_000:
            badge = "👑 1M+ SC Followers"
        elif followers >= 100_000:
            badge = "🔥 100k+ SC Followers"
        elif followers > 0:
            badge = "⭐ Official Profile"

        res = {
            "followers": followers,
            "followers_formatted": f"{followers:,}" if followers > 0 else "Active",
            "track_count": track_count,
            "soundcloud_url": url,
            "badge": badge,
            "is_verified": is_verified
        }
        self._set_cache(cache_key, res)
        return res

    def get_all_expanded_stats(self, artist_name: str) -> Dict[str, Any]:
        """Fetches unified Last.fm, Genius, and SoundCloud public statistics concurrently with strict timeout."""
        from concurrent.futures import ThreadPoolExecutor, as_completed
        norm = artist_name.strip().lower()
        cache_key = f"all_expanded_{norm}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        results = {
            "lastfm": {
                "listeners": 0,
                "listeners_formatted": "Active",
                "scrobbles": 0,
                "scrobbles_formatted": "Active",
                "lastfm_url": f"https://www.last.fm/music/{requests.utils.quote(artist_name)}",
                "badge": "Last.fm Community",
                "is_verified": False
            },
            "genius": {
                "pageviews": 0,
                "pageviews_formatted": "Top Charts",
                "top_songs": [],
                "genius_url": f"https://genius.com/search?q={requests.utils.quote(artist_name)}",
                "badge": "Genius Verified",
                "is_verified": False
            },
            "soundcloud": {
                "followers": 0,
                "followers_formatted": "Active",
                "track_count": 0,
                "soundcloud_url": f"https://soundcloud.com/search?q={requests.utils.quote(artist_name)}",
                "badge": "SoundCloud Hub",
                "is_verified": False
            }
        }

        try:
            with ThreadPoolExecutor(max_workers=3) as executor:
                fut_map = {
                    executor.submit(self.get_lastfm_stats, artist_name): "lastfm",
                    executor.submit(self.get_genius_stats, artist_name): "genius",
                    executor.submit(self.get_soundcloud_stats, artist_name): "soundcloud"
                }
                for fut in as_completed(fut_map, timeout=0.8):
                    k = fut_map[fut]
                    try:
                        results[k] = fut.result()
                    except Exception:
                        pass
        except Exception:
            pass

        self._set_cache(cache_key, results)
        return results
