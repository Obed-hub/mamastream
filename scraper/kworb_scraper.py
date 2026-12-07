import re
import datetime
from typing import List, Optional, Dict, Any

from scraper.config import KWORB_BASE_URL, COUNTRIES
from scraper.models import (
    ChartEntry,
    ChartResponse,
    ArtistStreamEntry,
    ListenerEntry,
    ArtistSongEntry,
    ArtistDiscography,
    TrackBreakdown,
    CountryTrackStats,
)
from scraper.utils import (
    fetch_html,
    clean_int,
    clean_millions_to_int,
    extract_spotify_id,
    KworbTableParser,
)

class KworbScraper:
    """Scraper for Kworb.net Spotify charts and statistics."""

    def __init__(self):
        self.base_url = KWORB_BASE_URL

    def get_available_countries(self) -> List[Dict[str, str]]:
        """Returns list of supported countries with codes, names, and flags."""
        return [
            {"code": code, "name": info[1], "flag": info[2], "slug": info[0]}
            for code, info in COUNTRIES.items()
        ]

    def _resolve_country(self, country: str) -> tuple[str, str, str]:
        """Resolves country input to (slug, name, flag)."""
        key = country.lower().strip()
        if key in COUNTRIES:
            slug, name, flag = COUNTRIES[key]
            return slug, name, flag
        # Fallback to global
        return "global", "Global", "🌐"

    def get_daily_chart(self, country: str = "global", use_cache: bool = True) -> ChartResponse:
        """Fetches and parses the daily Spotify chart for a given country or global."""
        slug, name, flag = self._resolve_country(country)
        url = f"{self.base_url}/country/{slug}_daily.html"
        html = fetch_html(url, use_cache=use_cache)

        parser = KworbTableParser()
        parser.feed(html)

        if not parser.tables:
            raise ValueError(f"No chart table found for country: {country}")

        table = parser.tables[0]
        entries: List[ChartEntry] = []

        # Row 0 is header: ['Pos', 'P+', 'Artist and Title', 'Days', 'Pk', '(x?)', 'Streams', 'Streams+', '7Day', '7Day+', 'Total']
        for row in table[1:]:
            if len(row) < 7:
                continue

            pos_text = row[0]["text"]
            rank = clean_int(pos_text)
            if rank == 0:
                continue

            change_text = row[1]["text"] if len(row) > 1 else "="
            artist_title_cell = row[2] if len(row) > 2 else {"text": "", "links": [], "link_texts": []}
            full_title = artist_title_cell["text"]

            # Parse Artist and Song Title
            artist = "Unknown"
            title = full_title
            artist_id = None
            track_id = None
            featured_artists = []

            # Extract IDs and names from links
            links = artist_title_cell.get("links", [])
            link_texts = artist_title_cell.get("link_texts", [])

            for href, ltext in zip(links, link_texts):
                if "/artist/" in href:
                    aid = extract_spotify_id(href)
                    if not artist_id:
                        artist_id = aid
                        artist = ltext or artist
                    else:
                        featured_artists.append({"artist_id": aid, "name": ltext})
                elif "/track/" in href:
                    track_id = extract_spotify_id(href)
                    if ltext:
                        title = ltext

            # If title is still "Artist - Song", split cleanly
            if " - " in full_title and title == full_title:
                parts = full_title.split(" - ", 1)
                if artist == "Unknown":
                    artist = parts[0].strip()
                title = parts[1].strip()

            days = clean_int(row[3]["text"]) if len(row) > 3 else 0
            peak = clean_int(row[4]["text"]) if len(row) > 4 else 0
            peak_cnt = row[5]["text"].strip() if len(row) > 5 else ""

            daily_streams = clean_int(row[6]["text"]) if len(row) > 6 else 0
            daily_diff = clean_int(row[7]["text"]) if len(row) > 7 else 0
            seven_day = clean_int(row[8]["text"]) if len(row) > 8 else 0
            seven_day_diff = clean_int(row[9]["text"]) if len(row) > 9 else 0
            total_streams = clean_int(row[10]["text"]) if len(row) > 10 else 0

            # Calculate previous rank
            prev_rank = None
            if change_text == "=":
                prev_rank = rank
            elif change_text.startswith("+"):
                diff = clean_int(change_text)
                prev_rank = rank + diff
            elif change_text.startswith("-"):
                diff = clean_int(change_text)
                prev_rank = max(1, rank - abs(diff))

            spotify_url = f"https://open.spotify.com/track/{track_id}" if track_id else None
            spotify_artist_url = f"https://open.spotify.com/artist/{artist_id}" if artist_id else None

            entries.append(
                ChartEntry(
                    rank=rank,
                    previous_rank=prev_rank,
                    change=change_text,
                    title=title,
                    artist=artist,
                    artist_id=artist_id,
                    track_id=track_id,
                    featured_artists=featured_artists,
                    days_on_chart=days,
                    peak_rank=peak,
                    peak_count=peak_cnt,
                    daily_streams=daily_streams,
                    daily_streams_change=daily_diff,
                    seven_day_streams=seven_day,
                    seven_day_change=seven_day_diff,
                    total_streams=total_streams,
                    spotify_url=spotify_url,
                    spotify_artist_url=spotify_artist_url,
                )
            )

        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return ChartResponse(
            chart_type="daily",
            country=slug,
            country_name=name,
            flag=flag,
            updated_at=now_str,
            total_entries=len(entries),
            entries=entries,
        )

    def get_weekly_chart(self, country: str = "global", use_cache: bool = True) -> ChartResponse:
        """Fetches and parses the weekly Spotify chart for a given country or global."""
        slug, name, flag = self._resolve_country(country)
        url = f"{self.base_url}/country/{slug}_weekly.html"
        html = fetch_html(url, use_cache=use_cache)

        parser = KworbTableParser()
        parser.feed(html)

        if not parser.tables:
            raise ValueError(f"No weekly chart table found for country: {country}")

        table = parser.tables[0]
        entries: List[ChartEntry] = []

        for row in table[1:]:
            if len(row) < 6:
                continue

            rank = clean_int(row[0]["text"])
            if rank == 0:
                continue

            change_text = row[1]["text"] if len(row) > 1 else "="
            artist_title_cell = row[2] if len(row) > 2 else {"text": "", "links": [], "link_texts": []}
            full_title = artist_title_cell["text"]

            artist = "Unknown"
            title = full_title
            artist_id = None
            track_id = None
            featured_artists = []

            links = artist_title_cell.get("links", [])
            link_texts = artist_title_cell.get("link_texts", [])

            for href, ltext in zip(links, link_texts):
                if "/artist/" in href:
                    aid = extract_spotify_id(href)
                    if not artist_id:
                        artist_id = aid
                        artist = ltext or artist
                    else:
                        featured_artists.append({"artist_id": aid, "name": ltext})
                elif "/track/" in href:
                    track_id = extract_spotify_id(href)
                    if ltext:
                        title = ltext

            if " - " in full_title and title == full_title:
                parts = full_title.split(" - ", 1)
                if artist == "Unknown":
                    artist = parts[0].strip()
                title = parts[1].strip()

            days = clean_int(row[3]["text"]) if len(row) > 3 else 0
            peak = clean_int(row[4]["text"]) if len(row) > 4 else 0
            peak_cnt = row[5]["text"].strip() if len(row) > 5 else ""

            # Weekly charts often put weekly streams in column 6
            streams = clean_int(row[6]["text"]) if len(row) > 6 else 0
            streams_diff = clean_int(row[7]["text"]) if len(row) > 7 else 0
            total_streams = clean_int(row[8]["text"]) if len(row) > 8 else 0

            entries.append(
                ChartEntry(
                    rank=rank,
                    change=change_text,
                    title=title,
                    artist=artist,
                    artist_id=artist_id,
                    track_id=track_id,
                    featured_artists=featured_artists,
                    days_on_chart=days,
                    peak_rank=peak,
                    peak_count=peak_cnt,
                    daily_streams=0,
                    seven_day_streams=streams,
                    seven_day_change=streams_diff,
                    total_streams=total_streams,
                    spotify_url=f"https://open.spotify.com/track/{track_id}" if track_id else None,
                    spotify_artist_url=f"https://open.spotify.com/artist/{artist_id}" if artist_id else None,
                )
            )

        now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return ChartResponse(
            chart_type="weekly",
            country=slug,
            country_name=name,
            flag=flag,
            updated_at=now_str,
            total_entries=len(entries),
            entries=entries,
        )

    def get_top_artists(self, limit: int = 200, use_cache: bool = True) -> List[ArtistStreamEntry]:
        """Fetches the most streamed artists of all time on Spotify."""
        url = f"{self.base_url}/artists.html"
        html = fetch_html(url, use_cache=use_cache)

        parser = KworbTableParser()
        parser.feed(html)

        if not parser.tables:
            return []

        table = parser.tables[0]
        results: List[ArtistStreamEntry] = []

        # Table headers: ['Artist', 'Streams', 'Daily', 'As lead', 'Solo', 'As feature']
        for idx, row in enumerate(table[1:], start=1):
            if len(row) < 3:
                continue

            artist_cell = row[0]
            artist_name = artist_cell["text"]
            if not artist_name or artist_name.lower() in ("artist", "streams"):
                continue

            artist_id = None
            if artist_cell.get("links"):
                artist_id = extract_spotify_id(artist_cell["links"][0])

            # Values are listed in millions (e.g. '144,222.8' -> 144.2B)
            total_streams = clean_millions_to_int(row[1]["text"]) if len(row) > 1 else 0
            daily_streams = clean_millions_to_int(row[2]["text"]) if len(row) > 2 else 0
            lead_streams = clean_millions_to_int(row[3]["text"]) if len(row) > 3 else 0
            solo_streams = clean_millions_to_int(row[4]["text"]) if len(row) > 4 else 0
            feat_streams = clean_millions_to_int(row[5]["text"]) if len(row) > 5 else 0

            results.append(
                ArtistStreamEntry(
                    rank=idx,
                    artist_name=artist_name,
                    artist_id=artist_id,
                    total_streams=total_streams,
                    daily_streams=daily_streams,
                    tracks_count=0,
                    lead_streams=lead_streams,
                    feat_streams=feat_streams,
                    solo_streams=solo_streams,
                    spotify_url=f"https://open.spotify.com/artist/{artist_id}" if artist_id else None,
                )
            )
            if len(results) >= limit:
                break

        return results

    def get_top_listeners(self, limit: int = 200, use_cache: bool = True) -> List[ListenerEntry]:
        """Fetches the top artists by monthly listeners."""
        url = f"{self.base_url}/listeners.html"
        html = fetch_html(url, use_cache=use_cache)

        parser = KworbTableParser()
        parser.feed(html)

        if not parser.tables:
            return []

        table = parser.tables[0]
        results: List[ListenerEntry] = []

        for row in table[1:]:
            if len(row) < 5:
                continue

            rank = clean_int(row[0]["text"])
            if rank == 0:
                continue

            artist_cell = row[1]
            artist_name = artist_cell["text"]
            artist_id = None
            if artist_cell.get("links"):
                artist_id = extract_spotify_id(artist_cell["links"][0])

            monthly_listeners = clean_int(row[2]["text"]) if len(row) > 2 else 0
            daily_change = clean_int(row[3]["text"]) if len(row) > 3 else 0
            peak_rank = clean_int(row[4]["text"]) if len(row) > 4 else 0
            peak_listeners = clean_int(row[5]["text"]) if len(row) > 5 else 0

            results.append(
                ListenerEntry(
                    rank=rank,
                    artist_name=artist_name,
                    artist_id=artist_id,
                    monthly_listeners=monthly_listeners,
                    daily_change=daily_change,
                    peak_rank=peak_rank,
                    peak_listeners=peak_listeners,
                    spotify_url=f"https://open.spotify.com/artist/{artist_id}" if artist_id else None,
                )
            )
            if len(results) >= limit:
                break

        return results

    def get_artist_discography(self, artist_id: str, use_cache: bool = True) -> ArtistDiscography:
        """Fetches complete song stream tallies and discography breakdown for an artist."""
        clean_id = (extract_spotify_id(artist_id) or artist_id).strip()
        import urllib.parse
        encoded_id = urllib.parse.quote(clean_id)
        url = f"{self.base_url}/artist/{encoded_id}_songs.html"
        html = fetch_html(url, use_cache=use_cache)

        # Extract artist name from title
        name_match = re.search(r"<title>Spotify - (.*?) - Songs</title>", html, re.IGNORECASE)
        if not name_match:
            name_match = re.search(r"<title>(.*?) - Spotify.*?</title>", html, re.IGNORECASE)
        artist_name = name_match.group(1).strip() if name_match else f"Artist {clean_id}"

        parser = KworbTableParser()
        parser.feed(html)

        summary: Dict[str, Dict[str, Any]] = {}
        songs: List[ArtistSongEntry] = []

        if len(parser.tables) >= 1:
            # First table is summary (Total, As lead, Solo, As feature)
            sum_table = parser.tables[0]
            if len(sum_table) >= 4:
                # row 0: ['', 'Total', 'As lead', 'Solo', 'As feature (*)']
                # row 1: Streams
                # row 2: Daily
                # row 3: Tracks
                for r in sum_table[1:4]:
                    metric_name = r[0]["text"]
                    summary[metric_name] = {
                        "total": clean_int(r[1]["text"]) if len(r) > 1 else 0,
                        "as_lead": clean_int(r[2]["text"]) if len(r) > 2 else 0,
                        "solo": clean_int(r[3]["text"]) if len(r) > 3 else 0,
                        "as_feature": clean_int(r[4]["text"]) if len(r) > 4 else 0,
                    }

        # Second table (or rest of first table) is individual songs
        song_table = parser.tables[1] if len(parser.tables) > 1 else parser.tables[0]
        song_rank = 1

        for row in song_table:
            if len(row) < 3:
                continue
            # Header check
            if "Song Title" in row[0]["text"] or "Streams" in row[0]["text"]:
                continue

            title_cell = row[0]
            title = title_cell["text"]
            if not title or title.lower() in ("streams", "daily", "tracks"):
                continue

            track_id = None
            if title_cell.get("links"):
                track_id = extract_spotify_id(title_cell["links"][0])

            total_str = clean_int(row[1]["text"]) if len(row) > 1 else 0
            daily_str = clean_int(row[2]["text"]) if len(row) > 2 else 0

            songs.append(
                ArtistSongEntry(
                    rank=song_rank,
                    title=title,
                    track_id=track_id,
                    total_streams=total_str,
                    daily_streams=daily_str,
                    spotify_url=f"https://open.spotify.com/track/{track_id}" if track_id else None,
                )
            )
            song_rank += 1

        return ArtistDiscography(
            artist_id=clean_id,
            artist_name=artist_name,
            spotify_url=f"https://open.spotify.com/artist/{clean_id}",
            summary=summary,
            total_songs=len(songs),
            songs=songs,
        )

    def get_artist_albums(self, artist_id: str, use_cache: bool = True) -> List[Dict[str, Any]]:
        """Fetches official studio album stream rankings and daily streams from Kworb."""
        clean_id = (extract_spotify_id(artist_id) or artist_id).strip()
        import urllib.parse
        encoded_id = urllib.parse.quote(clean_id)
        url = f"{self.base_url}/artist/{encoded_id}_albums.html"
        html = fetch_html(url, use_cache=use_cache)
        if not html or "<table" not in html:
            return []

        parser = KworbTableParser()
        parser.feed(html)
        if not parser.tables:
            return []

        albums: List[Dict[str, Any]] = []
        for row in parser.tables[0]:
            if len(row) < 2:
                continue
            title_raw = row[0]["text"].strip()
            if not title_raw or "album title" in title_raw.lower() or "streams" in title_raw.lower():
                continue
            clean_title = re.sub(r'^[^\w\s]+', '', title_raw).strip()
            tot = clean_int(row[1]["text"]) if len(row) > 1 else 0
            dai = clean_int(row[2]["text"]) if len(row) > 2 else 0
            alb_id = extract_spotify_id(row[0]["links"][0]) if row[0].get("links") else None
            badge = "💎 100M+ Album" if tot >= 100_000_000 else ("🔥 10M+ Album" if tot >= 10_000_000 else "💿 Studio Album")
            albums.append({
                "id": alb_id or f"kw_{abs(hash(clean_title)) % 10000000}",
                "title": clean_title,
                "total_streams": tot,
                "total_streams_formatted": f"{tot:,}",
                "total_streams_compact": f"{tot / 1_000_000:.1f}M" if tot >= 1_000_000 else f"{tot:,}",
                "daily_streams": dai,
                "daily_streams_formatted": f"{dai:,}" if dai else "-",
                "badge": badge,
                "spotify_url": f"https://open.spotify.com/album/{alb_id}" if alb_id else None,
                "source": "kworb_verified"
            })
        return albums

    def get_track_breakdown(self, track_id: str, use_cache: bool = True) -> TrackBreakdown:
        """Fetches country-by-country stream breakdown and history for a track."""
        clean_id = extract_spotify_id(track_id) or track_id
        url = f"{self.base_url}/track/{clean_id}.html"
        html = fetch_html(url, use_cache=use_cache)

        # Title extraction
        tmatch = re.search(r"<title>Spotify - (.*?)</title>", html)
        full_title = tmatch.group(1).strip() if tmatch else f"Track {clean_id}"
        artist = None
        title = full_title
        if " - " in full_title:
            parts = full_title.split(" - ", 1)
            artist = parts[0].strip()
            title = parts[1].strip()

        parser = KworbTableParser()
        parser.feed(html)

        country_stats: List[CountryTrackStats] = []
        recent_history: List[Dict[str, Any]] = []

        if parser.tables:
            table = parser.tables[0]
            # row 0: Country codes ['Date', 'Global', 'US', 'DE', ...]
            # row 1: 'Total'
            # row 2: 'Peak'
            # row 3+: Historical dates
            if len(table) >= 3:
                header_row = [c["text"] for c in table[0]]
                total_row = [c["text"] for c in table[1]]
                peak_row = [c["text"] for c in table[2]]

                for col_idx in range(1, len(header_row)):
                    code = header_row[col_idx]
                    total_val = clean_int(total_row[col_idx]) if col_idx < len(total_row) else 0
                    peak_str = peak_row[col_idx] if col_idx < len(peak_row) else ""
                    # peak format is like "1 (48,248,811)"
                    peak_rank = None
                    peak_streams = None
                    pm = re.search(r"(\d+)\s*\(([\d,]+)\)", peak_str)
                    if pm:
                        peak_rank = clean_int(pm.group(1))
                        peak_streams = clean_int(pm.group(2))
                    else:
                        peak_rank = clean_int(peak_str)

                    # Lookup country name
                    c_info = COUNTRIES.get(code.lower(), (code.lower(), code, "🌍"))
                    country_stats.append(
                        CountryTrackStats(
                            country_code=code,
                            country_name=c_info[1],
                            peak_rank=peak_rank,
                            peak_streams=peak_streams,
                            total_streams=total_val,
                        )
                    )

                # History rows
                for h_row in table[3:15]:  # past 12 entries
                    if not h_row:
                        continue
                    dt = h_row[0]["text"]
                    global_val = h_row[1]["text"] if len(h_row) > 1 else ""
                    recent_history.append({"date": dt, "global_stats": global_val})

        global_total = None
        if country_stats:
            global_stat = next((c for c in country_stats if c.country_code.lower() == "global"), None)
            if global_stat:
                global_total = global_stat.total_streams

        return TrackBreakdown(
            track_id=clean_id,
            title=title,
            artist=artist,
            spotify_url=f"https://open.spotify.com/track/{clean_id}",
            total_global_streams=global_total,
            countries=country_stats,
            recent_history=recent_history,
        )
