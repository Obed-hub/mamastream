"""
Ultimate High-Speed Kworb & Spotify Multi-Platform Scraper for mama.stream
Synchronizes complete artist discographies, track streams, daily streams, 
and studio album rankings across all artists in the catalog.
"""

import os
import re
import time
import logging
import argparse
from typing import Dict, Any, List, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

from scraper.storage import StorageEngine
from scraper.kworb_scraper import KworbScraper
from scraper.track_count_updater import TrackCountUpdater

logger = logging.getLogger("UltimateScraper")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")


class UltimateScraper:
    def __init__(self, storage: Optional[StorageEngine] = None, max_workers: int = 6):
        self.storage = storage or StorageEngine()
        self.kworb = KworbScraper()
        self.updater = TrackCountUpdater(storage=self.storage, kworb=self.kworb)
        self.max_workers = max_workers

    def get_artists_needing_sync(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Finds artists who either:
        1. Have tracks_count == 0 (no tracks in DB)
        2. Have total_streams == 0 or missing
        3. Prioritizes African artists and top streaming artists first
        """
        query = """
            SELECT a.id, a.name, a.total_streams, a.tracks_count, a.is_african, a.country
            FROM artists a
            LEFT JOIN tracks t ON a.id = t.artist_id
            GROUP BY a.id
            HAVING COUNT(t.id) < 3 OR a.total_streams = 0 OR a.total_streams IS NULL
            ORDER BY 
                a.is_african DESC,
                CASE WHEN a.country IN ('Nigeria', 'South Africa', 'Ghana', 'Kenya', 'Tanzania') THEN 1 ELSE 2 END,
                a.total_streams DESC
        """
        if limit:
            query += f" LIMIT {int(limit)}"

        with self.storage._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query)
            return [dict(r) for r in cursor.fetchall()]

    def sync_single_artist(self, artist_id: str, artist_name: str) -> Dict[str, Any]:
        """Scrapes and saves songs, albums, and total streams for one artist."""
        t0 = time.time()
        try:
            res = self.updater.sync_artist_discography(artist_id, artist_name)
            dt = time.time() - t0
            if res.get("status") == "success":
                logger.info(f"✅ Synced {artist_name} ({artist_id}): {res.get('tracks_count')} tracks in {dt:.2f}s")
            else:
                err_msg = str(res.get('reason', res.get('error', '')))
                logger.warning(f"⚠️ Skipped {artist_name} ({artist_id}): {err_msg}")
                if "404" in err_msg:
                    try:
                        with self.storage._get_connection() as conn:
                            conn.execute("DELETE FROM artists WHERE id = ? AND tracks_count = 0", (artist_id,))
                            conn.commit()
                    except Exception:
                        pass
            return res
        except Exception as e:
            logger.error(f"❌ Failed {artist_name} ({artist_id}): {e}")
            return {"status": "error", "error": str(e), "artist_id": artist_id}

    def run(self, limit: Optional[int] = None, batch_size: int = 30) -> Dict[str, Any]:
        """Runs parallel discography and album scraping across all target artists."""
        targets = self.get_artists_needing_sync(limit=limit)
        total_targets = len(targets)
        logger.info(f"🚀 Ultimate Scraper started: {total_targets} artists queued for sync using {self.max_workers} threads.")

        if not targets:
            logger.info("🎉 All artists already have verified tracks and discographies in DB!")
            return {"status": "complete", "synced": 0, "total": 0}

        success_count = 0
        error_count = 0
        skipped_count = 0
        total_tracks_saved = 0

        # Process in batches to keep memory & database lock contention minimal
        for i in range(0, total_targets, batch_size):
            batch = targets[i:i + batch_size]
            logger.info(f"📦 Processing batch {i // batch_size + 1}/{(total_targets + batch_size - 1) // batch_size} ({len(batch)} artists)...")

            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {
                    executor.submit(self.sync_single_artist, art["id"], art["name"]): art
                    for art in batch
                }
                for fut in as_completed(futures):
                    art = futures[fut]
                    try:
                        res = fut.result()
                        if res.get("status") == "success":
                            success_count += 1
                            total_tracks_saved += res.get("tracks_saved", 0)
                        elif res.get("status") == "skipped":
                            skipped_count += 1
                        else:
                            error_count += 1
                    except Exception as exc:
                        logger.error(f"Execution error on {art.get('name')}: {exc}")
                        error_count += 1

            # Brief courtesy delay between batches to respect Kworb servers
            time.sleep(1.0)

        # Final database reconciliation
        logger.info("🔄 Running post-scrape stream count reconciliation...")
        self.updater.reconcile_from_db()

        logger.info(f"✨ Ultimate Scraper finished! Success: {success_count}, Skipped: {skipped_count}, Errors: {error_count}, Tracks Saved: {total_tracks_saved}")
        return {
            "status": "complete",
            "total_artists_queued": total_targets,
            "success_count": success_count,
            "skipped_count": skipped_count,
            "error_count": error_count,
            "total_tracks_saved": total_tracks_saved
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ultimate Kworb & Spotify Multi-Platform Scraper")
    parser.add_argument("--limit", type=int, default=50, help="Number of artists to sync (default: 50, use 0 for all)")
    parser.add_argument("--workers", type=int, default=6, help="Worker threads (default: 6)")
    args = parser.parse_args()

    limit = None if args.limit <= 0 else args.limit
    scraper = UltimateScraper(max_workers=args.workers)
    scraper.run(limit=limit)
