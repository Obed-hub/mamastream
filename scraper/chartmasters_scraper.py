"""
ChartMasters Scraper (chartmasters.org)
Scrapes all-time Spotify streaming data from ChartMasters:
- Top 1,000 Most Streamed Artists of All Time
- Lead vs. Featured streams breakdown & 1 Billion / 100 Million milestones
- Top 4,000+ Most Streamed Songs on Spotify
- African artists & tracks in all-time global Spotify charts
"""

import re
import html as html_lib
import datetime
from typing import List, Dict, Any, Optional
from scraper.models import ChartMastersArtist, ChartMastersSong
from scraper.utils import clean_int, fetch_html

# Known African artists for automatic classification
AFRICAN_ARTISTS_MAP = {
    "burna boy": ("Nigeria", "🇳🇬"),
    "rema": ("Nigeria", "🇳🇬"),
    "wizkid": ("Nigeria", "🇳🇬"),
    "tems": ("Nigeria", "🇳🇬"),
    "tyla": ("South Africa", "🇿🇦"),
    "asake": ("Nigeria", "🇳🇬"),
    "ayra starr": ("Nigeria", "🇳🇬"),
    "davido": ("Nigeria", "🇳🇬"),
    "ckay": ("Nigeria", "🇳🇬"),
    "omah lay": ("Nigeria", "🇳🇬"),
    "shallipopi": ("Nigeria", "🇳🇬"),
    "fireboy dml": ("Nigeria", "🇳🇬"),
    "olamide": ("Nigeria", "🇳🇬"),
    "tiwa savage": ("Nigeria", "🇳🇬"),
    "ruger": ("Nigeria", "🇳🇬"),
    "black sherif": ("Ghana", "🇬🇭"),
    "master kg": ("South Africa", "🇿🇦"),
    "diamond platnumz": ("Tanzania", "🇹🇿"),
    "kizz daniel": ("Nigeria", "🇳🇬"),
    "victony": ("Nigeria", "🇳🇬"),
    "sarkodie": ("Ghana", "🇬🇭"),
    "stonebwoy": ("Ghana", "🇬🇭"),
    "fally ipupa": ("DR Congo", "🇨🇩"),
    "aya nakamura": ("Mali / France", "🇲🇱"),
}


class ChartMastersScraper:
    def __init__(self, base_url: str = "https://chartmasters.org"):
        self.base_url = base_url.rstrip("/")
        self._artists_cache: List[ChartMastersArtist] = []
        self._songs_cache: List[ChartMastersSong] = []
        self._cache_timestamp: Optional[str] = None

    def _is_african_artist(self, artist_name: str) -> tuple[bool, Optional[str]]:
        art_lower = artist_name.lower().strip()
        for known, (country, flag) in AFRICAN_ARTISTS_MAP.items():
            # Exact match or word boundary check (avoid single letter partial matches)
            if art_lower == known or f" {known} " in f" {art_lower} " or art_lower.startswith(f"{known} ") or art_lower.endswith(f" {known}"):
                return True, f"{flag} {country}"
        return False, None

    def get_most_streamed_artists(self, limit: int = 1000, use_cache: bool = True) -> List[ChartMastersArtist]:
        """
        Scrapes top artists of all time on Spotify from ChartMasters:
        - Table 1: Rank, Artist, Total Streams (up to 1,000 artists)
        - Table 2: Lead Streams, Tracks, 1B count, 100M count, Feat Streams
        """
        if use_cache and self._artists_cache:
            return self._artists_cache[:limit]

        url = f"{self.base_url}/most-streamed-artists-ever-on-spotify/"
        html = fetch_html(url, use_cache=use_cache)

        tables = re.findall(r'<table[^>]*>(.*?)</table>', html, re.DOTALL)
        if not tables:
            return []

        # Parse Table 2 (Detailed stats: Tracks, 1B, 100M, Feat Streams)
        detailed_map = {}
        if len(tables) >= 2:
            rows_t2 = re.findall(r'<tr[^>]*>(.*?)</tr>', tables[1], re.DOTALL)
            for r in rows_t2:
                cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.DOTALL)]
                if len(cells) >= 12 and cells[1].isdigit():
                    # Format: ['+', '1', '1', '', 'Taylor Swift  Up to date data', '131,826,954,116', '540', '29', '272', '423', '488', '1,361,113,128']
                    raw_artist = cells[4].replace("Up to date data", "").strip()
                    detailed_map[raw_artist.lower()] = {
                        "lead_streams": clean_int(cells[5]),
                        "tracks": clean_int(cells[6]),
                        "over_1b": clean_int(cells[7]),
                        "over_100m": clean_int(cells[8]),
                        "over_10m": clean_int(cells[9]),
                        "over_1m": clean_int(cells[10]),
                        "feat_streams": clean_int(cells[11]),
                    }

        # Parse Table 1 (Rank, Artist, Total Streams)
        artists: List[ChartMastersArtist] = []
        rows_t1 = re.findall(r'<tr[^>]*>(.*?)</tr>', tables[0], re.DOTALL)
        for r in rows_t1:
            cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.DOTALL)]
            if len(cells) >= 3 and cells[0].isdigit():
                rank = int(cells[0])
                artist_name = html_lib.unescape(cells[1].strip())
                total_streams = clean_int(cells[2])

                # Check details from Table 2
                detail = detailed_map.get(artist_name.lower(), {})
                lead_streams = detail.get("lead_streams", total_streams)
                feat_streams = detail.get("feat_streams", 0)
                tracks_count = detail.get("tracks")
                over_1b = detail.get("over_1b")
                over_100m = detail.get("over_100m")
                over_10m = detail.get("over_10m")
                over_1m = detail.get("over_1m")

                is_african, country_str = self._is_african_artist(artist_name)

                artists.append(
                    ChartMastersArtist(
                        rank=rank,
                        artist=artist_name,
                        lead_streams=lead_streams,
                        feat_streams=feat_streams,
                        total_streams=total_streams,
                        tracks_count=tracks_count,
                        tracks_over_1b=over_1b,
                        tracks_over_100m=over_100m,
                        tracks_over_10m=over_10m,
                        tracks_over_1m=over_1m,
                        is_african=is_african,
                        country=country_str,
                    )
                )

        self._artists_cache = artists
        return artists[:limit]

    def get_most_streamed_songs(self, limit: int = 500, use_cache: bool = True) -> List[ChartMastersSong]:
        """
        Scrapes top 4,000+ most streamed songs in Spotify history from ChartMasters:
        - Rank, Artist, Song Title, Streams, Daily Streams, Release Year
        """
        if use_cache and self._songs_cache:
            return self._songs_cache[:limit]

        url = f"{self.base_url}/most-streamed-songs-spotify/"
        html = fetch_html(url, use_cache=use_cache)

        tables = re.findall(r'<table[^>]*>(.*?)</table>', html, re.DOTALL)
        if not tables:
            return []

        # Parse Table 2 for Daily Streams and Release Year mapping
        daily_year_map = {}
        if len(tables) >= 2:
            rows_t2 = re.findall(r'<tr[^>]*>(.*?)</tr>', tables[1], re.DOTALL)
            for r in rows_t2:
                cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.DOTALL)]
                if len(cells) >= 8 and cells[1].isdigit():
                    # Format: ['+', '1', '1', '', 'Blinding LightsThe Weeknd', '5,671,825,846', '1,658,040', '2019']
                    key = cells[4].lower().strip()
                    daily_year_map[key] = {
                        "daily": clean_int(cells[6]),
                        "year": clean_int(cells[7]) if cells[7].isdigit() else None
                    }

        songs: List[ChartMastersSong] = []
        rows_t1 = re.findall(r'<tr[^>]*>(.*?)</tr>', tables[0], re.DOTALL)
        for r in rows_t1:
            cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.DOTALL)]
            if len(cells) >= 4 and cells[0].isdigit():
                rank = int(cells[0])
                artist = html_lib.unescape(cells[1].strip())
                title = html_lib.unescape(cells[2].strip())
                streams = clean_int(cells[3])

                key = (title + artist).lower().replace(" ", "")
                # Find matching daily/year if available
                daily = None
                year = None
                for k, v in daily_year_map.items():
                    if title.lower() in k:
                        daily = v["daily"]
                        year = v["year"]
                        break

                is_african, _ = self._is_african_artist(artist)

                songs.append(
                    ChartMastersSong(
                        rank=rank,
                        artist=artist,
                        song=title,
                        streams=streams,
                        daily_streams=daily,
                        release_year=year,
                        is_over_1b=streams >= 1_000_000_000,
                        is_over_100m=streams >= 100_000_000,
                        is_african=is_african,
                    )
                )

        self._songs_cache = songs
        return songs[:limit]

    def get_african_artists(self, use_cache: bool = True) -> List[ChartMastersArtist]:
        """Filters all African superstars in the ChartMasters all-time ranking."""
        artists = self.get_most_streamed_artists(limit=1000, use_cache=use_cache)
        return [a for a in artists if a.is_african]

    def get_african_songs(self, use_cache: bool = True) -> List[ChartMastersSong]:
        """Filters all African songs appearing in the ChartMasters most streamed songs chart."""
        songs = self.get_most_streamed_songs(limit=4500, use_cache=use_cache)
        return [s for s in songs if s.is_african]
