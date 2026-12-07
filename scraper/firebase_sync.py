"""
Cloud Firestore Database Sync Engine
Syncs verified Spotify & Kworb stream counts, discographies, milestones,
and Billions Club lists directly to Google Cloud Firestore (Firebase).
"""

import os
import subprocess
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from google.oauth2.credentials import Credentials
from google.cloud import firestore

from scraper.storage import StorageEngine
from scraper.chartmasters_scraper import ChartMastersScraper
from scraper.african_music import HISTORICAL_MILESTONES

DEFAULT_PROJECT_ID = "omoope-e814f"

class FirebaseDatabaseSync:
    def __init__(self, project_id: str = DEFAULT_PROJECT_ID, storage: Optional[StorageEngine] = None):
        self.project_id = project_id
        self.storage = storage or StorageEngine()
        self._db: Optional[firestore.Client] = None

    def get_client(self) -> firestore.Client:
        """Returns initialized Firestore client using local gcloud token or environment."""
        if self._db is not None:
            return self._db

        try:
            # First try default environment/ADC
            self._db = firestore.Client(project=self.project_id)
            # Test call
            _ = list(self._db.collections())
            return self._db
        except Exception:
            pass

        # Fallback to local gcloud access token
        try:
            token = subprocess.check_output(
                "gcloud.cmd auth print-access-token" if os.name == "nt" else "gcloud auth print-access-token",
                shell=True
            ).decode().strip()
            creds = Credentials(token)
            self._db = firestore.Client(project=self.project_id, credentials=creds)
            return self._db
        except Exception as e:
            raise RuntimeError(f"Could not initialize Cloud Firestore client for project '{self.project_id}': {e}")

    def sync_artists(self) -> Dict[str, Any]:
        """Syncs all catalog artists from SQLite to Firestore collection 'artists'."""
        db = self.get_client()
        artists = self.storage.get_artists(limit=200)
        col_ref = db.collection("artists")

        batch = db.batch()
        synced_count = 0
        now_iso = datetime.now(timezone.utc).isoformat()

        for a in artists:
            doc_id = a["id"]
            doc_ref = col_ref.document(doc_id)
            data = {
                "id": a["id"],
                "name": a["name"],
                "country": a["country"],
                "flag": a["flag"],
                "genre": a["genre"],
                "image_url": a["image_url"],
                "total_streams": a["total_streams"],
                "daily_streams": a["daily_streams"] or 0,
                "monthly_listeners": a.get("monthly_listeners") or 0,
                "tracks_count": a.get("tracks_count") or 0,
                "tracks_over_100m": a.get("tracks_over_100m") or 0,
                "tracks_over_1b": a.get("tracks_over_1b") or 0,
                "is_african": bool(a.get("is_african")),
                "spotify_url": a.get("spotify_url"),
                "updated_at": now_iso
            }
            batch.set(doc_ref, data, merge=True)
            synced_count += 1

        batch.commit()
        return {"status": "success", "collection": "artists", "count": synced_count}

    def sync_milestones(self) -> Dict[str, Any]:
        """Syncs historical streaming milestones to Firestore collection 'milestones'."""
        db = self.get_client()
        col_ref = db.collection("milestones")
        batch = db.batch()

        for idx, m in enumerate(HISTORICAL_MILESTONES, start=1):
            doc_id = f"milestone_{idx}"
            doc_ref = col_ref.document(doc_id)
            data = {
                "id": doc_id,
                "milestone": m.get("milestone"),
                "artist": m.get("artist"),
                "track": m.get("track"),
                "year": m.get("year"),
                "details": m.get("details"),
                "category": m.get("category"),
                "badge": m.get("badge"),
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            batch.set(doc_ref, data, merge=True)

        batch.commit()
        return {"status": "success", "collection": "milestones", "count": len(HISTORICAL_MILESTONES)}

    def sync_tracks(self, limit: int = 500) -> Dict[str, Any]:
        """
        Syncs top tracks from SQLite to Firestore collection 'tracks' using batched writes.
        Uses Spotify Track ID as document ID for zero-bloat updates.
        """
        db = self.get_client()
        tracks = self.storage.get_tracks(limit=limit)
        col_ref = db.collection("tracks")

        # Firestore batches allow max 500 operations per batch
        now_iso = datetime.now(timezone.utc).isoformat()
        total_synced = 0

        chunk_size = 450
        for i in range(0, len(tracks), chunk_size):
            chunk = tracks[i:i + chunk_size]
            batch = db.batch()
            for t in chunk:
                # Use track_id or fallback to sanitized title+artist
                tid = t.get("track_id") or f"{t.get('artist_name')}_{t.get('title')}".lower().replace(" ", "_")
                # Remove slashes from doc id
                doc_id = tid.replace("/", "_").replace("\\", "_")[:80]
                doc_ref = col_ref.document(doc_id)
                data = {
                    "track_id": t.get("track_id"),
                    "title": t.get("title"),
                    "artist_name": t.get("artist_name"),
                    "artist_id": t.get("artist_id"),
                    "total_streams": t.get("total_streams"),
                    "daily_streams": t.get("daily_streams") or 0,
                    "is_lead": bool(t.get("is_lead")),
                    "is_over_100m": bool(t.get("is_over_100m")),
                    "is_over_1b": bool(t.get("is_over_1b")),
                    "is_african": bool(t.get("is_african")),
                    "spotify_url": t.get("spotify_url"),
                    "updated_at": now_iso
                }
                batch.set(doc_ref, data, merge=True)
                total_synced += 1
            batch.commit()

        return {"status": "success", "collection": "tracks", "count": total_synced}

    def sync_billions_club(self, limit: int = 150) -> Dict[str, Any]:
        """Syncs top Billions Club tracks to Firestore collection 'billions_club'."""
        db = self.get_client()
        cm = ChartMastersScraper()
        songs = cm.get_most_streamed_songs(limit=limit, use_cache=True)
        billions = [s for s in songs if s.is_over_1b]

        col_ref = db.collection("billions_club")
        batch = db.batch()
        now_iso = datetime.now(timezone.utc).isoformat()

        for idx, s in enumerate(billions, start=1):
            doc_id = f"1b_rank_{idx:03d}"
            doc_ref = col_ref.document(doc_id)
            data = {
                "billions_rank": idx,
                "song": s.song,
                "artist": s.artist,
                "streams": s.streams,
                "daily_streams": s.daily_streams,
                "release_year": s.release_year,
                "is_african": s.is_african,
                "estimated_payout_usd": f"${int(s.streams * 0.0035):,} - ${int(s.streams * 0.0045):,}",
                "updated_at": now_iso
            }
            batch.set(doc_ref, data, merge=True)

        batch.commit()
        return {"status": "success", "collection": "billions_club", "count": len(billions)}

    def sync_all(self, track_limit: int = 500) -> Dict[str, Any]:
        """Runs complete sync across all collections."""
        r_art = self.sync_artists()
        r_mil = self.sync_milestones()
        r_trk = self.sync_tracks(limit=track_limit)
        r_bil = self.sync_billions_club()

        # Update metadata doc
        db = self.get_client()
        db.collection("metadata").document("spotkworb_sync").set({
            "last_synced_at": datetime.now(timezone.utc).isoformat(),
            "project_id": self.project_id,
            "artists_count": r_art["count"],
            "milestones_count": r_mil["count"],
            "tracks_count": r_trk["count"],
            "billions_count": r_bil["count"],
            "engine": "SpotKworb Firebase Sync Engine"
        }, merge=True)

        return {
            "project_id": self.project_id,
            "artists": r_art["count"],
            "milestones": r_mil["count"],
            "tracks": r_trk["count"],
            "billions_club": r_bil["count"],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    def get_firestore_stats(self) -> Dict[str, Any]:
        """Queries collection sizes and sync status from Firestore."""
        db = self.get_client()
        stats = {
            "project_id": self.project_id,
            "status": "connected",
            "database": "(default)",
            "collections": ["artists", "tracks", "milestones", "billions_club", "metadata"]
        }

        # Check metadata document for exact sync tallies
        try:
            meta_doc = db.collection("metadata").document("spotkworb_sync").get(timeout=10)
            if meta_doc.exists:
                stats["metadata"] = meta_doc.to_dict()
        except Exception as e:
            stats["metadata"] = {"error": str(e)}

        return stats

        return stats
