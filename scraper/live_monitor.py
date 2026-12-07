import time
import threading
import datetime
from typing import Dict, List, Optional, Callable, Any

from scraper.kworb_scraper import KworbScraper
from scraper.storage import StorageEngine
from scraper.models import ChartResponse, LiveUpdateDiff

class LiveMonitor:
    """
    Live background monitoring engine that periodically scrapes charts,
    tracks streaming velocity and position changes, and emits live diff alerts.
    """

    def __init__(
        self,
        scraper: Optional[KworbScraper] = None,
        storage: Optional[StorageEngine] = None,
        poll_interval: int = 120,
        countries: Optional[List[str]] = None,
    ):
        self.scraper = scraper or KworbScraper()
        self.storage = storage or StorageEngine()
        self.poll_interval = poll_interval
        self.countries = countries or ["global", "us", "uk"]

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._listeners: List[Callable[[Dict[str, Any]], None]] = []

        # Previous state: (chart_type, country) -> {track_id: ChartEntry}
        self._previous_charts: Dict[str, Dict[str, Any]] = {}
        # Recent live events log (ring buffer)
        self.recent_events: List[Dict[str, Any]] = []
        self.last_poll_time: Optional[str] = None
        self.poll_count: int = 0

    def add_listener(self, callback: Callable[[Dict[str, Any]], None]):
        """Registers a callback for live change events."""
        self._listeners.append(callback)

    def _emit(self, event: Dict[str, Any]):
        self.recent_events.insert(0, event)
        if len(self.recent_events) > 100:
            self.recent_events.pop()

        for cb in self._listeners:
            try:
                cb(event)
            except Exception as e:
                print(f"[LiveMonitor] Listener error: {e}")

    def check_for_updates(self, country: str = "global") -> Optional[LiveUpdateDiff]:
        """Polls a country's chart and calculates diff against prior state."""
        try:
            # Force fresh scrape (use_cache=False)
            current_chart = self.scraper.get_daily_chart(country=country, use_cache=False)
            self.storage.save_chart_snapshot(current_chart)

            chart_key = f"daily_{country}"
            prev_map = self._previous_charts.get(chart_key, {})
            current_map = {e.track_id or f"{e.artist}-{e.title}": e for e in current_chart.entries}

            top_climbers = []
            top_gainers = []
            new_entries = []

            for key, entry in current_map.items():
                if key not in prev_map:
                    if prev_map:  # only mark NEW if we had a previous baseline
                        new_entries.append({
                            "rank": entry.rank,
                            "title": entry.title,
                            "artist": entry.artist,
                            "streams": entry.daily_streams,
                            "track_id": entry.track_id,
                            "spotify_url": entry.spotify_url,
                        })
                else:
                    prev_entry = prev_map[key]
                    rank_jump = prev_entry.rank - entry.rank
                    if rank_jump >= 3:
                        top_climbers.append({
                            "rank": entry.rank,
                            "previous_rank": prev_entry.rank,
                            "jump": f"+{rank_jump}",
                            "title": entry.title,
                            "artist": entry.artist,
                            "streams": entry.daily_streams,
                            "spotify_url": entry.spotify_url,
                        })

                    stream_gain = entry.daily_streams - prev_entry.daily_streams
                    if stream_gain > 50_000:
                        top_gainers.append({
                            "rank": entry.rank,
                            "title": entry.title,
                            "artist": entry.artist,
                            "gain": stream_gain,
                            "total_daily": entry.daily_streams,
                            "spotify_url": entry.spotify_url,
                        })

            # Save state
            self._previous_charts[chart_key] = current_map
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self.last_poll_time = now_iso
            self.poll_count += 1

            diff = LiveUpdateDiff(
                timestamp=now_iso,
                chart_type="daily",
                country=country,
                top_climbers=sorted(top_climbers, key=lambda x: int(x["jump"].replace("+", "")), reverse=True)[:5],
                top_stream_gainers=sorted(top_gainers, key=lambda x: x["gain"], reverse=True)[:5],
                new_entries=new_entries[:5],
                total_tracks_tracked=len(current_chart.entries),
            )

            # Emit live event
            event_payload = {
                "type": "chart_update",
                "timestamp": now_iso,
                "country": country,
                "country_name": current_chart.country_name,
                "flag": current_chart.flag,
                "total_entries": len(current_chart.entries),
                "top_1": current_chart.entries[0].dict() if current_chart.entries else None,
                "new_entries_count": len(new_entries),
                "climbers_count": len(top_climbers),
                "diff": diff.dict(),
            }
            self._emit(event_payload)
            return diff

        except Exception as e:
            print(f"[LiveMonitor] Poll error for {country}: {e}")
            return None

    def _monitor_loop(self):
        print(f"[LiveMonitor] Started live background loop (poll interval: {self.poll_interval}s)")
        while self._running:
            for country in self.countries:
                if not self._running:
                    break
                self.check_for_updates(country=country)
                time.sleep(2)  # brief polite pause between countries

            # Wait for next interval
            for _ in range(self.poll_interval):
                if not self._running:
                    break
                time.sleep(1)

    def start(self):
        """Starts monitoring thread."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stops monitoring thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        print("[LiveMonitor] Stopped.")

