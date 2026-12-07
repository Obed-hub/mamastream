"""
Automatic Track Count Reconciler & Daily Discography Updater for SpotKworb
Reconciles artists.tracks_count, tracks_over_100m, and tracks_over_1b daily from
verified Kworb discographies and local SQLite track records.
"""

import os
import sys
import time
import logging
import argparse
import datetime
from typing import Dict, Any, List

from scraper.storage import StorageEngine
from scraper.kworb_scraper import KworbScraper

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("track_count_updater")


class TrackCountUpdater:
    def __init__(self, storage: StorageEngine = None, kworb: KworbScraper = None):
        self.storage = storage or StorageEngine()
        self.kworb = kworb or KworbScraper()

    def reconcile_from_db(self) -> Dict[str, Any]:
        """
        Ultra-fast (<50ms) reconciliation: updates artists.tracks_count, tracks_over_100m,
        and tracks_over_1b directly from the tracks table for all artists with stored tracks.
        """
        logger.info("Starting internal database track count reconciliation...")
        t0 = time.time()
        with self.storage._get_connection() as conn:
            cursor = conn.cursor()

            # Find artists whose counts currently differ
            cursor.execute("""
                SELECT a.id, a.name, a.tracks_count as old_count,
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
            diff_artists = [dict(r) for r in cursor.fetchall()]

            # Execute bulk update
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
                WHERE EXISTS (
                    SELECT 1 FROM tracks WHERE tracks.artist_id = artists.id
                )
            """)
            conn.commit()

        duration = time.time() - t0
        logger.info(f"Reconciliation complete in {duration:.3f}s. Updated {len(diff_artists)} mismatched artists.")
        return {
            "status": "success",
            "updated_artists": len(diff_artists),
            "sample_changes": diff_artists[:10],
            "duration_seconds": round(duration, 3)
        }

    def sync_artist_discography(self, artist_id: str, artist_name: str = None) -> Dict[str, Any]:
        """
        Fetches full verified song tallies from Kworb, writes individual track rows
        to SQLite, and sets exact tracks_count, 100M+ and 1B+ counts for the artist.
        """
        try:
            disco = self.kworb.get_artist_discography(artist_id)
            if not disco or not disco.songs:
                return {"status": "skipped", "reason": "No discography on Kworb"}

            art_name = artist_name or disco.artist_name or "Unknown"
            track_rows = []
            c100m = 0
            c1b = 0

            for song in disco.songs:
                tot = song.total_streams or 0
                if tot >= 1_000_000_000:
                    c1b += 1
                if tot >= 100_000_000:
                    c100m += 1

                tid = song.track_id or f"{artist_id}_{abs(hash(song.title))}"
                is_lead = 0 if (song.title and song.title.startswith("*")) else 1
                clean_title = song.title.lstrip("* ").strip()

                track_rows.append({
                    "id": tid,
                    "artist_id": artist_id,
                    "artist_name": art_name,
                    "title": clean_title,
                    "total_streams": tot,
                    "daily_streams": song.daily_streams or 0,
                    "is_lead": is_lead,
                    "is_over_100m": 1 if tot >= 100_000_000 else 0,
                    "is_over_1b": 1 if tot >= 1_000_000_000 else 0,
                    "spotify_url": song.spotify_url or f"https://open.spotify.com/track/{tid}"
                })

            # Save all tracks in one transaction
            self.storage.upsert_tracks_batch(track_rows)

            tot_streams = disco.summary.get("Streams", {}).get("total") or sum(r["total_streams"] for r in track_rows)
            tot_daily = disco.summary.get("Daily", {}).get("total") or sum(r["daily_streams"] for r in track_rows)
            tot_tracks = disco.summary.get("Tracks", {}).get("total") or len(track_rows)

            # Update artist metrics
            with self.storage._get_connection() as conn:
                conn.execute("""
                    UPDATE artists
                    SET total_streams = CASE WHEN ? > 0 THEN ? ELSE total_streams END,
                        daily_streams = CASE WHEN ? > 0 THEN ? ELSE daily_streams END,
                        tracks_count = ?,
                        tracks_over_100m = ?,
                        tracks_over_1b = ?,
                        updated_at = datetime('now')
                    WHERE id = ?
                """, (tot_streams, tot_streams, tot_daily, tot_daily, tot_tracks, c100m, c1b, artist_id))
                conn.commit()

            # Also fetch and store verified Kworb albums
            try:
                kw_albums = self.kworb.get_artist_albums(artist_id)
                if kw_albums:
                    art_row = self.storage.get_artist_by_id(artist_id)
                    is_afr = 1 if (art_row and art_row.get("is_african")) else 0
                    for ka in kw_albums:
                        ka["artist_id"] = artist_id
                        ka["artist_name"] = art_name
                        ka["is_african"] = is_afr
                    self.storage.upsert_albums_batch(kw_albums)
            except Exception as e_alb:
                logger.warning(f"Failed to fetch Kworb albums for {artist_id}: {e_alb}")

            logger.info(f"Synced {art_name} ({artist_id}): {tot_tracks} tracks ({c100m} 100M+, {c1b} 1B+)")
            return {
                "status": "success",
                "artist_id": artist_id,
                "artist_name": art_name,
                "tracks_count": tot_tracks,
                "tracks_over_100m": c100m,
                "tracks_over_1b": c1b,
                "tracks_saved": len(track_rows)
            }
        except Exception as e:
            logger.error(f"Error syncing discography for {artist_id}: {e}")
            return {"status": "error", "error": str(e)}

    def run_daily_update(self, limit: int = 100, pause_seconds: float = 0.5) -> Dict[str, Any]:
        """
        Daily automated sync process:
        1. Fast internal reconciliation of all existing tracks.
        2. Priority sync for top artists whose tracks_count == 0 (ranked by total_streams).
        """
        t0 = time.time()
        logger.info(f"=== Starting Daily Track Count & Discography Update (limit={limit}) ===")

        # Step 1: Reconcile DB
        recon_result = self.reconcile_from_db()

        # Step 2: Find top artists needing full discography sync
        with self.storage._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, total_streams, is_african
                FROM artists
                WHERE tracks_count = 0 OR tracks_count IS NULL
                ORDER BY is_african DESC, total_streams DESC
                LIMIT ?
            """, (limit,))
            target_artists = [dict(r) for r in cursor.fetchall()]

        logger.info(f"Found {len(target_artists)} priority artists with missing track counts.")
        synced_count = 0
        total_tracks_added = 0

        for idx, art in enumerate(target_artists, 1):
            art_id = art["id"]
            name = art["name"]
            logger.info(f"[{idx}/{len(target_artists)}] Syncing {name} ({art_id})...")
            res = self.sync_artist_discography(art_id, name)
            if res.get("status") == "success":
                synced_count += 1
                total_tracks_added += res.get("tracks_saved", 0)
            if pause_seconds > 0:
                time.sleep(pause_seconds)

        total_duration = time.time() - t0
        logger.info(f"=== Daily Update Finished in {total_duration:.1f}s. Synced {synced_count} artists, {total_tracks_added} tracks added. ===")
        return {
            "reconciled_existing": recon_result.get("updated_artists", 0),
            "artists_targeted": len(target_artists),
            "artists_synced": synced_count,
            "tracks_added": total_tracks_added,
            "total_duration_seconds": round(total_duration, 2),
            "completed_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
        }


def main():
    parser = argparse.ArgumentParser(description="Daily Track Count & Discography Updater")
    parser.add_argument("--limit", type=int, default=50, help="Number of zero-track artists to sync")
    parser.add_argument("--reconcile-only", action="store_true", help="Only run internal DB reconciliation")
    parser.add_argument("--artist-id", type=str, default=None, help="Sync a specific artist by Spotify ID")
    parser.add_argument("--pause", type=float, default=0.3, help="Pause seconds between network requests")
    args = parser.parse_args()

    updater = TrackCountUpdater()

    if args.artist_id:
        res = updater.sync_artist_discography(args.artist_id)
        print(res)
    elif args.reconcile_only:
        res = updater.reconcile_from_db()
        print(res)
    else:
        res = updater.run_daily_update(limit=args.limit, pause_seconds=args.pause)
        print(res)


if __name__ == "__main__":
    main()
