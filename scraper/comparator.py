"""
Real-time Artist Tally & Head-to-Head Comparison Engine
Compares artists across all-time Spotify streams, daily velocities,
100M+ & 1B+ milestone tracks, and payout estimates.
"""

from typing import List, Dict, Any, Optional
from scraper.storage import StorageEngine
from scraper.analytics_extras import ALL_TIME_AFRICAN_ALBUMS
import math

class ArtistComparator:
    def __init__(self, storage: Optional[StorageEngine] = None):
        self.storage = storage or StorageEngine()

    def compare_artists(self, artist_identifiers: List[str]) -> Dict[str, Any]:
        """
        Takes a list of artist names or Spotify IDs and builds a comprehensive
        head-to-head tally comparison.
        """
        if not artist_identifiers:
            artist_identifiers = ["Wizkid", "Burna Boy", "Davido"]

        selected_artists = []

        for ident in artist_identifiers:
            clean_ident = ident.strip()
            if not clean_ident:
                continue
            
            # Match by Spotify ID or Name (case-insensitive) using direct DB lookup
            matched = self.storage.get_artist_by_id(clean_ident) or self.storage.get_artist_by_name(clean_ident)
            
            if matched and not any(a["id"] == matched["id"] for a in selected_artists):
                selected_artists.append(matched)

        if not selected_artists:
            return {
                "error": "No matching artists found in database.",
                "artists": [],
                "tally": {}
            }

        # Calculate collective streams
        collective_streams = sum(a["total_streams"] for a in selected_artists)
        collective_daily = sum(a["daily_streams"] or 0 for a in selected_artists)

        # Sort artists by total streams descending
        selected_artists.sort(key=lambda x: x["total_streams"], reverse=True)

        artist_profiles = []
        for rank, a in enumerate(selected_artists, start=1):
            tot = a["total_streams"]
            daily = a["daily_streams"] or 0
            share_pct = round((tot / collective_streams * 100), 2) if collective_streams > 0 else 0
            daily_share_pct = round((daily / collective_daily * 100), 2) if collective_daily > 0 else 0

            # Top 5 tracks for this artist
            top_tracks_raw = self.storage.get_tracks(artist_id=a["id"], limit=5)
            top_tracks = [
                {
                    "title": t["title"],
                    "total_streams": t["total_streams"],
                    "daily_streams": t["daily_streams"],
                    "is_over_100m": bool(t["is_over_100m"]),
                    "is_over_1b": bool(t["is_over_1b"]),
                    "spotify_url": t["spotify_url"]
                }
                for t in top_tracks_raw
            ]

            # Estimated payouts ($0.0035 to $0.0045 / stream)
            payout_low = tot * 0.0035
            payout_high = tot * 0.0045

            artist_profiles.append({
                "rank": rank,
                "id": a["id"],
                "name": a["name"],
                "country": a["country"],
                "flag": a["flag"],
                "genre": a["genre"],
                "image_url": a["image_url"],
                "total_streams": tot,
                "daily_streams": daily,
                "share_percentage": share_pct,
                "daily_share_percentage": daily_share_pct,
                "tracks_count": a["tracks_count"],
                "tracks_over_100m": a["tracks_over_100m"],
                "tracks_over_1b": a["tracks_over_1b"],
                "estimated_payout_usd": f"${payout_low:,.0f} - ${payout_high:,.0f}",
                "spotify_url": a["spotify_url"],
                "top_tracks": top_tracks
            })

        # Pairwise and gap analysis
        leader = artist_profiles[0] if artist_profiles else None
        runner_up = artist_profiles[1] if len(artist_profiles) > 1 else None

        gap_analysis = None
        if leader and runner_up:
            stream_gap = leader["total_streams"] - runner_up["total_streams"]
            daily_gap = runner_up["daily_streams"] - leader["daily_streams"]
            
            projected_days = None
            velocity_status = "widening"
            if daily_gap > 0:
                projected_days = int(stream_gap / daily_gap) if daily_gap > 0 else None
                velocity_status = f"{runner_up['name']} is gaining by +{daily_gap:,} streams/day"
            else:
                velocity_status = f"{leader['name']} is extending lead by +{abs(daily_gap):,} streams/day"

            gap_analysis = {
                "leader_name": leader["name"],
                "runner_up_name": runner_up["name"],
                "stream_gap": stream_gap,
                "stream_gap_formatted": f"{stream_gap:,}",
                "daily_velocity_diff": daily_gap,
                "velocity_status": velocity_status,
                "projected_catchup_days": projected_days
            }

        return {
            "query_artists": artist_identifiers,
            "collective_total_streams": collective_streams,
            "collective_daily_streams": collective_daily,
            "artists_count": len(artist_profiles),
            "artists": artist_profiles,
            "gap_analysis": gap_analysis,
            "comparison_title": " vs. ".join([a["name"] for a in artist_profiles[:3]])
        }

    def compare_albums(self, album1_query: str, album2_query: str) -> Dict[str, Any]:
        """
        Head-to-head comparison between two albums: total streams, average streams per track,
        release year, top hits, and lead stream gap.
        """
        def find_album(q: str):
            q_clean = q.lower().strip()
            for alb in ALL_TIME_AFRICAN_ALBUMS:
                if q_clean in alb["title"].lower() or q_clean in alb["artist"].lower():
                    return alb
            return None

        a1 = find_album(album1_query)
        a2 = find_album(album2_query)

        if not a1 or not a2:
            return {
                "error": f"One or both albums not found. Matched '{album1_query}': {bool(a1)}, Matched '{album2_query}': {bool(a2)}"
            }

        s1 = a1["total_streams"]
        s2 = a2["total_streams"]
        tc1 = a1["track_count"]
        tc2 = a2["track_count"]

        avg1 = round(s1 / tc1) if tc1 > 0 else 0
        avg2 = round(s2 / tc2) if tc2 > 0 else 0

        gap = abs(s1 - s2)
        leader = a1 if s1 >= s2 else a2
        trailer = a2 if s1 >= s2 else a1

        # Revenue estimates ($0.0038/stream)
        rate = 0.0038
        payout1_usd = round(s1 * rate, 2)
        payout2_usd = round(s2 * rate, 2)

        return {
            "comparison_title": f"{a1['title']} vs {a2['title']}",
            "album1": {
                **a1,
                "avg_streams_per_track": avg1,
                "payout_usd": payout1_usd
            },
            "album2": {
                **a2,
                "avg_streams_per_track": avg2,
                "payout_usd": payout2_usd
            },
            "analysis": {
                "leader_title": leader["title"],
                "leader_artist": leader["artist"],
                "gap_streams": gap,
                "gap_streams_formatted": f"{gap:,}",
                "avg_per_track_diff": abs(avg1 - avg2),
                "summary": f"{leader['title']} by {leader['artist']} leads by {gap:,} streams ({round(gap/1_000_000, 1)}M streams)"
            }
        }

