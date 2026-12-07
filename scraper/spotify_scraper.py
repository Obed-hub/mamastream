import os
import json
import time
import base64
import urllib.request
import urllib.parse
from typing import Dict, List, Optional, Any

from scraper.config import (
    SPOTIFY_PUBLIC_CHARTS_URL,
    SPOTIFY_OEMBED_URL,
    REQUEST_TIMEOUT,
    USER_AGENT,
)
from scraper.models import SpotifyOfficialChart, SpotifyOfficialTrack
from scraper.utils import extract_spotify_id

class SpotifyScraper:
    """Scraper and official client for live Spotify charts, search, and metadata."""

    def __init__(self):
        self.client_id = os.getenv("SPOTIFY_CLIENT_ID", "")
        self.client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "")
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0

    def has_api_credentials(self) -> bool:
        """Returns True if official Spotify developer credentials are configured."""
        return bool(self.client_id and self.client_secret)

    def get_access_token(self) -> Optional[str]:
        """Obtains or renews Spotify OAuth Client Credentials Bearer token."""
        if not self.has_api_credentials():
            return None

        # Return cached token if still valid (with 60s buffer)
        if self._access_token and time.time() < self._token_expires_at - 60:
            return self._access_token

        auth_str = f"{self.client_id}:{self.client_secret}"
        auth_base64 = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

        data = urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8")
        req = urllib.request.Request(
            "https://accounts.spotify.com/api/token",
            data=data,
            headers={
                "Authorization": f"Basic {auth_base64}",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": USER_AGENT,
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                res_json = json.loads(resp.read().decode("utf-8"))
                self._access_token = res_json.get("access_token")
                expires_in = res_json.get("expires_in", 3600)
                self._token_expires_at = time.time() + expires_in
                return self._access_token
        except Exception as e:
            print(f"[SpotifyScraper] Failed to obtain access token: {e}")
            return None

    def _api_request(self, endpoint: str) -> Optional[Dict[str, Any]]:
        """Makes an authenticated call to Spotify Web API (api.spotify.com)."""
        token = self.get_access_token()
        if not token:
            return None

        url = f"https://api.spotify.com/v1/{endpoint.lstrip('/')}"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            }
        )

        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[SpotifyScraper] API request failed ({url}): {e}")
            return None

    def search(self, query: str, search_type: str = "artist,track,album", limit: int = 10) -> Dict[str, Any]:
        """
        Searches Spotify catalog for artists, tracks, and albums via official API.
        """
        encoded_query = urllib.parse.quote_plus(query)
        res = self._api_request(f"search?q={encoded_query}&type={search_type}&limit={limit}")
        if not res:
            return {"artists": [], "tracks": [], "albums": [], "query": query}

        parsed_artists = []
        if "artists" in res and "items" in res["artists"]:
            for a in res["artists"]["items"]:
                images = a.get("images", [])
                image_url = images[0]["url"] if images else None
                parsed_artists.append({
                    "id": a.get("id"),
                    "name": a.get("name"),
                    "image_url": image_url,
                    "spotify_url": a.get("external_urls", {}).get("spotify"),
                    "uri": a.get("uri"),
                })

        parsed_tracks = []
        if "tracks" in res and "items" in res["tracks"]:
            for t in res["tracks"]["items"]:
                album = t.get("album", {})
                album_images = album.get("images", [])
                cover_url = album_images[0]["url"] if album_images else None
                artists_names = [art.get("name") for art in t.get("artists", [])]
                parsed_tracks.append({
                    "id": t.get("id"),
                    "name": t.get("name"),
                    "title": t.get("name"),
                    "artists": artists_names,
                    "artist_names": ", ".join(artists_names),
                    "album_name": album.get("name"),
                    "release_date": album.get("release_date"),
                    "cover_url": cover_url,
                    "duration_ms": t.get("duration_ms"),
                    "explicit": t.get("explicit", False),
                    "spotify_url": t.get("external_urls", {}).get("spotify"),
                    "uri": t.get("uri"),
                })

        parsed_albums = []
        if "albums" in res and "items" in res["albums"]:
            for alb in res["albums"]["items"]:
                images = alb.get("images", [])
                cover_url = images[0]["url"] if images else None
                artist_objs = alb.get("artists", [])
                artist_names = [art.get("name") for art in artist_objs]
                artist_id = artist_objs[0].get("id") if artist_objs else None
                parsed_albums.append({
                    "id": alb.get("id"),
                    "name": alb.get("name"),
                    "title": alb.get("name"),
                    "artist_name": ", ".join(artist_names),
                    "artist_id": artist_id,
                    "release_date": alb.get("release_date"),
                    "release_year": alb.get("release_date", "").split("-")[0] if alb.get("release_date") else None,
                    "total_tracks": alb.get("total_tracks"),
                    "cover_url": cover_url,
                    "spotify_url": alb.get("external_urls", {}).get("spotify"),
                    "uri": alb.get("uri"),
                })

        return {
            "query": query,
            "artists": parsed_artists,
            "tracks": parsed_tracks,
            "albums": parsed_albums,
        }

    def get_artist(self, artist_id: str) -> Optional[Dict[str, Any]]:
        """Fetches artist details from official Spotify Web API."""
        clean_id = extract_spotify_id(artist_id) or artist_id
        res = self._api_request(f"artists/{clean_id}")
        if not res:
            return None
        images = res.get("images", [])
        return {
            "id": res.get("id"),
            "name": res.get("name"),
            "image_url": images[0]["url"] if images else None,
            "images": images,
            "spotify_url": res.get("external_urls", {}).get("spotify"),
            "uri": res.get("uri"),
        }

    def get_track(self, track_id: str) -> Optional[Dict[str, Any]]:
        """Fetches track details from official Spotify Web API."""
        clean_id = extract_spotify_id(track_id) or track_id
        res = self._api_request(f"tracks/{clean_id}")
        if not res:
            return None
        album = res.get("album", {})
        album_images = album.get("images", [])
        cover_url = album_images[0]["url"] if album_images else None
        return {
            "id": res.get("id"),
            "name": res.get("name"),
            "artists": [a.get("name") for a in res.get("artists", [])],
            "artist_ids": [a.get("id") for a in res.get("artists", [])],
            "album_name": album.get("name"),
            "album_id": album.get("id"),
            "release_date": album.get("release_date"),
            "duration_ms": res.get("duration_ms"),
            "explicit": res.get("explicit", False),
            "cover_url": cover_url,
            "spotify_url": res.get("external_urls", {}).get("spotify"),
            "uri": res.get("uri"),
        }

    def get_artist_albums(self, artist_id: str, limit: int = 20, include_groups: str = "album") -> List[Dict[str, Any]]:
        """Fetches discography releases (studio albums, deluxes) for an artist with automatic pagination."""
        clean_id = extract_spotify_id(artist_id) or artist_id
        releases = []
        offset = 0
        seen_ids = set()

        while len(releases) < limit:
            batch_limit = min(10, limit - len(releases))
            query_str = f"include_groups={include_groups}&limit={batch_limit}&offset={offset}" if include_groups else f"limit={batch_limit}&offset={offset}"
            res = self._api_request(f"artists/{clean_id}/albums?{query_str}")
            if not res or "items" not in res or not res["items"]:
                break

            items = res["items"]
            for a in items:
                alb_id = a.get("id")
                if not alb_id or alb_id in seen_ids:
                    continue
                seen_ids.add(alb_id)
                images = a.get("images", [])
                releases.append({
                    "id": alb_id,
                    "name": a.get("name"),
                    "album_type": a.get("album_type"),
                    "release_date": a.get("release_date"),
                    "total_tracks": a.get("total_tracks"),
                    "cover_url": images[0]["url"] if images else None,
                    "spotify_url": a.get("external_urls", {}).get("spotify"),
                })
                if len(releases) >= limit:
                    break

            offset += len(items)
            if len(items) < batch_limit:
                break

        return releases

    def get_album_tracks(self, album_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetches tracklist for a specific album from official Spotify Web API."""
        clean_id = extract_spotify_id(album_id) or album_id
        res = self._api_request(f"albums/{clean_id}/tracks?limit={limit}")
        if not res or "items" not in res:
            return []
        tracks = []
        for t in res.get("items", []):
            tracks.append({
                "id": t.get("id"),
                "name": t.get("name"),
                "title": t.get("name"),
                "track_number": t.get("track_number"),
                "duration_ms": t.get("duration_ms"),
                "spotify_url": t.get("external_urls", {}).get("spotify"),
            })
        return tracks

    def get_public_charts(self) -> List[SpotifyOfficialChart]:
        """Fetches the official public charts directly from charts.spotify.com backend."""
        req = urllib.request.Request(
            SPOTIFY_PUBLIC_CHARTS_URL,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            }
        )

        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        charts_list: List[SpotifyOfficialChart] = []
        views = data.get("chartEntryViewResponses", [])

        for view in views:
            display_chart = view.get("displayChart", {})
            chart_meta = display_chart.get("chartMetadata", {})
            title = chart_meta.get("readableTitle", "Spotify Chart")
            alias = chart_meta.get("alias", "")
            date_str = display_chart.get("date", "")
            entity_type = chart_meta.get("entityType", "TRACK")

            entries_parsed: List[Dict[str, Any]] = []
            for item in view.get("entries", []):
                entry_data = item.get("chartEntryData", {})
                rank = entry_data.get("currentRank", 0)
                peak = entry_data.get("peakRank", 0)
                streak = entry_data.get("appearancesOnChart", 0)

                parsed_item = {
                    "rank": rank,
                    "peak_rank": peak,
                    "appearances": streak,
                }

                if entity_type == "TRACK" and "trackMetadata" in item:
                    tmeta = item["trackMetadata"]
                    uri = tmeta.get("trackUri", "")
                    tid = extract_spotify_id(uri) or ""
                    artists = [a.get("name") for a in tmeta.get("artists", [])]
                    parsed_item.update({
                        "type": "track",
                        "title": tmeta.get("trackName", "Unknown"),
                        "track_id": tid,
                        "track_uri": uri,
                        "artists": artists,
                        "artist_names": ", ".join(artists),
                        "cover_art_url": tmeta.get("displayImageUri"),
                        "spotify_url": f"https://open.spotify.com/track/{tid}" if tid else None,
                        "release_date": tmeta.get("releaseDate"),
                    })

                elif entity_type == "ALBUM" and "albumMetadata" in item:
                    ameta = item["albumMetadata"]
                    uri = ameta.get("albumUri", "")
                    aid = extract_spotify_id(uri) or ""
                    artists = [a.get("name") for a in ameta.get("artists", [])]
                    parsed_item.update({
                        "type": "album",
                        "title": ameta.get("albumName", "Unknown"),
                        "album_id": aid,
                        "album_uri": uri,
                        "artists": artists,
                        "artist_names": ", ".join(artists),
                        "cover_art_url": ameta.get("displayImageUri"),
                        "spotify_url": f"https://open.spotify.com/album/{aid}" if aid else None,
                    })

                elif entity_type == "ARTIST" and "artistMetadata" in item:
                    armeta = item["artistMetadata"]
                    uri = armeta.get("artistUri", "")
                    aid = extract_spotify_id(uri) or ""
                    parsed_item.update({
                        "type": "artist",
                        "artist_name": armeta.get("artistName", "Unknown"),
                        "artist_id": aid,
                        "artist_uri": uri,
                        "cover_art_url": armeta.get("displayImageUri"),
                        "spotify_url": f"https://open.spotify.com/artist/{aid}" if aid else None,
                    })

                entries_parsed.append(parsed_item)

            charts_list.append(
                SpotifyOfficialChart(
                    title=title,
                    alias=alias,
                    date=date_str,
                    entity_type=entity_type,
                    entries=entries_parsed,
                )
            )

        return charts_list

    def get_oembed(self, spotify_url_or_uri: str) -> Dict[str, Any]:
        """
        Fetches open Spotify oEmbed metadata (cover art, iframe, embed code, title)
        without requiring any credentials.
        """
        url = spotify_url_or_uri
        if url.startswith("spotify:track:"):
            url = f"https://open.spotify.com/track/{url.split(':')[-1]}"
        elif url.startswith("spotify:artist:"):
            url = f"https://open.spotify.com/artist/{url.split(':')[-1]}"
        elif url.startswith("spotify:album:"):
            url = f"https://open.spotify.com/album/{url.split(':')[-1]}"

        encoded_url = urllib.parse.quote(url, safe="")
        endpoint = f"{SPOTIFY_OEMBED_URL}?url={encoded_url}"

        req = urllib.request.Request(
            endpoint,
            headers={"User-Agent": USER_AGENT}
        )

        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return {
                    "title": data.get("title"),
                    "thumbnail_url": data.get("thumbnail_url"),
                    "html": data.get("html"),
                    "iframe_url": data.get("iframe_url"),
                    "width": data.get("width"),
                    "height": data.get("height"),
                }
        except Exception as e:
            return {"error": str(e), "url": url}

    def enrich_track(self, track_id: str) -> Dict[str, Any]:
        """Enriches a track ID with official API metadata and oEmbed."""
        res = {"track_id": track_id, "spotify_url": f"https://open.spotify.com/track/{track_id}"}
        
        # Try official API first
        if self.has_api_credentials():
            track_info = self.get_track(track_id)
            if track_info:
                res.update({
                    "title": track_info.get("name"),
                    "artists": track_info.get("artists"),
                    "album": track_info.get("album_name"),
                    "release_date": track_info.get("release_date"),
                    "cover_art_url": track_info.get("cover_url"),
                    "duration_ms": track_info.get("duration_ms"),
                    "explicit": track_info.get("explicit"),
                })

        # Fallback / supplement with oEmbed
        oembed = self.get_oembed(f"https://open.spotify.com/track/{track_id}")
        if not res.get("cover_art_url"):
            res["cover_art_url"] = oembed.get("thumbnail_url")
        res["embed_html"] = oembed.get("html")
        res["embed_iframe_url"] = oembed.get("iframe_url")
        return res
