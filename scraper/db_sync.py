"""
Database Synchronizer & Seeder for SpotKworb
Populates SQLite relational tables with:
- Verified catalog artists and their official Spotify images
- Complete artist discographies and song playcounts
- 100M+ and 1B+ track milestones
- ChartMasters all-time global rankings
"""

import time
from typing import Dict, Any
from scraper.storage import StorageEngine
from scraper.kworb_scraper import KworbScraper
from scraper.spotify_scraper import SpotifyScraper
from scraper.african_music import AfricanMusicEngine, ARTISTS_CATALOG, HISTORICAL_MILESTONES
from scraper.chartmasters_scraper import ChartMastersScraper


def run_full_db_sync(
    storage: StorageEngine,
    kworb: KworbScraper,
    spotify: SpotifyScraper,
    african_engine: AfricanMusicEngine,
    chartmasters: ChartMastersScraper,
    sync_chartmasters: bool = True,
) -> Dict[str, Any]:
    """Runs a complete sync of artists, tracks, milestones, and ChartMasters into SQLite."""
    t0 = time.time()
    records_synced = 0
    synced_artists_count = 0
    synced_tracks_count = 0

    # 1. Seed Milestones
    storage.seed_milestones(HISTORICAL_MILESTONES)
    records_synced += len(HISTORICAL_MILESTONES)

    # 1.5. Sync All 3,000 Kworb Artists into SQLite
    try:
        top_artists = kworb.get_top_artists(limit=3500, use_cache=True)
        african_map = {a["id"]: a for a in ARTISTS_CATALOG}
        kworb_batch = []
        for a in top_artists:
            if not a.artist_id:
                continue
            cat = african_map.get(a.artist_id, {})
            kworb_batch.append({
                "id": a.artist_id,
                "name": a.artist_name,
                "country": cat.get("country"),
                "flag": cat.get("flag"),
                "genre": cat.get("genre"),
                "total_streams": a.total_streams,
                "daily_streams": a.daily_streams,
                "is_african": a.artist_id in african_map,
                "spotify_url": a.spotify_url or f"https://open.spotify.com/artist/{a.artist_id}",
            })
        if kworb_batch:
            storage.upsert_artists_batch(kworb_batch)
            records_synced += len(kworb_batch)
    except Exception as e:
        print(f"[DBSync] Error syncing 3000 Kworb artists: {e}")

    # 2. Sync Catalog Artists & Discography Tracks
    for a in ARTISTS_CATALOG:
        try:
            real_image = african_engine.get_artist_real_image(a["id"], a["name"])
            disco = kworb.get_artist_discography(a["id"], use_cache=True)
            total_streams = disco.summary.get("Streams", {}).get("total", 0)
            daily_streams = disco.summary.get("Daily", {}).get("total", 0)
            songs_100m = [s for s in disco.songs if s.total_streams >= 100_000_000]
            songs_1b = [s for s in disco.songs if s.total_streams >= 1_000_000_000]

            is_african = a["country"] != "United States"

            # Upsert Artist
            storage.upsert_artist({
                "id": a["id"],
                "name": a["name"],
                "country": a["country"],
                "flag": a["flag"],
                "genre": a["genre"],
                "image_url": real_image,
                "total_streams": total_streams,
                "daily_streams": daily_streams,
                "monthly_listeners": 0,
                "tracks_count": disco.total_songs,
                "tracks_over_100m": len(songs_100m),
                "tracks_over_1b": len(songs_1b),
                "is_african": is_african,
                "spotify_url": disco.spotify_url,
            })
            synced_artists_count += 1
            records_synced += 1

            # Upsert Tracks
            for s in disco.songs:
                tid = s.track_id or f"{a['id']}_{abs(hash(s.title)) % 1000000}"
                is_lead = not s.title.startswith("* ")
                clean_title = s.title.lstrip("* ").strip()

                storage.upsert_track({
                    "id": tid,
                    "artist_id": a["id"],
                    "artist_name": a["name"],
                    "title": clean_title,
                    "total_streams": s.total_streams,
                    "daily_streams": s.daily_streams or 0,
                    "is_lead": is_lead,
                    "is_african": is_african,
                    "spotify_url": f"https://open.spotify.com/track/{tid}" if s.track_id else disco.spotify_url,
                })
                synced_tracks_count += 1
                records_synced += 1

        except Exception as e:
            print(f"[DBSync] Error syncing artist {a['name']}: {e}")

    # 3. Sync ChartMasters Rankings
    if sync_chartmasters:
        try:
            cm_artists = chartmasters.get_most_streamed_artists(limit=100, use_cache=True)
            if cm_artists:
                storage.save_chartmasters_rankings(cm_artists)
                records_synced += len(cm_artists)
        except Exception as e:
            print(f"[DBSync] Error syncing ChartMasters: {e}")

    duration = round(time.time() - t0, 2)
    message = f"Synced {synced_artists_count} artists and {synced_tracks_count} tracks in {duration}s"
    storage.log_sync(source="full_sync", status="success", count=records_synced, message=message)

    return {
        "status": "success",
        "synced_artists": synced_artists_count,
        "synced_tracks": synced_tracks_count,
        "total_records_updated": records_synced,
        "duration_seconds": duration,
        "stats": storage.get_db_stats(),
    }
