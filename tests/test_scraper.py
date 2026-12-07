import unittest
from scraper.kworb_scraper import KworbScraper
from scraper.spotify_scraper import SpotifyScraper
from scraper.storage import StorageEngine
from scraper.live_monitor import LiveMonitor
from fastapi.testclient import TestClient
from api.app import app

class TestSpotifyKworbScraper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kworb = KworbScraper()
        cls.spotify = SpotifyScraper()
        cls.storage = StorageEngine(db_path=":memory:")
        cls.client = TestClient(app)

    def test_daily_chart(self):
        chart = self.kworb.get_daily_chart("global", use_cache=True)
        self.assertIsNotNone(chart)
        self.assertGreater(chart.total_entries, 50)
        top1 = chart.entries[0]
        self.assertEqual(top1.rank, 1)
        self.assertTrue(len(top1.title) > 0)
        self.assertTrue(len(top1.artist) > 0)

    def test_top_artists(self):
        artists = self.kworb.get_top_artists(limit=5, use_cache=True)
        self.assertEqual(len(artists), 5)
        self.assertEqual(artists[0].rank, 1)
        self.assertGreater(artists[0].total_streams, 1_000_000_000)

    def test_top_listeners(self):
        listeners = self.kworb.get_top_listeners(limit=5, use_cache=True)
        self.assertEqual(len(listeners), 5)
        self.assertEqual(listeners[0].rank, 1)
        self.assertGreater(listeners[0].monthly_listeners, 50_000_000)

    def test_spotify_public_charts(self):
        charts = self.spotify.get_public_charts()
        self.assertGreaterEqual(len(charts), 1)
        self.assertTrue(any(c.entity_type == "TRACK" for c in charts))

    def test_api_countries(self):
        resp = self.client.get("/api/countries")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(any(c["code"] == "global" for c in data))
        self.assertTrue(any(c["code"] == "us" for c in data))

    def test_api_daily_chart(self):
        resp = self.client.get("/api/charts/daily?country=global")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("entries", data)
        self.assertGreater(len(data["entries"]), 50)

    def test_api_export_csv(self):
        resp = self.client.get("/api/export/csv?type=daily&country=global")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp.headers["content-type"])

    def test_chartmasters_endpoints(self):
        resp1 = self.client.get("/api/chartmasters/artists?limit=5")
        self.assertEqual(resp1.status_code, 200)
        self.assertGreaterEqual(len(resp1.json()), 1)

        resp2 = self.client.get("/api/chartmasters/african/artists")
        self.assertEqual(resp2.status_code, 200)
        self.assertGreaterEqual(len(resp2.json()), 1)

    def test_database_endpoints(self):
        resp_stats = self.client.get("/api/db/stats")
        self.assertEqual(resp_stats.status_code, 200)
        self.assertIn("counts", resp_stats.json())

        resp_tracks = self.client.get("/api/db/tracks?limit=5")
        self.assertEqual(resp_tracks.status_code, 200)
        self.assertIsInstance(resp_tracks.json(), list)

        resp_artists = self.client.get("/api/db/artists?limit=5")
        self.assertEqual(resp_artists.status_code, 200)
        self.assertIsInstance(resp_artists.json(), list)

    def test_african_milestones(self):
        resp = self.client.get("/api/african/milestones")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(len(data) >= 5)
        self.assertTrue(any("Wizkid" in m["artist"] for m in data))
        self.assertTrue(any("Burna Boy" in m["artist"] for m in data))

if __name__ == "__main__":
    unittest.main()

