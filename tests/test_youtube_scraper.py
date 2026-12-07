import unittest
from scraper.youtube_scraper import YouTubeMusicScraper
from fastapi.testclient import TestClient
from api.app import app

class TestYouTubeMusicScraper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yt = YouTubeMusicScraper()
        cls.client = TestClient(app)

    def test_artist_channel_stats(self):
        stats = self.yt.get_artist_channel_stats("Burna Boy")
        self.assertIsNotNone(stats)
        self.assertIn("video_count", stats)
        self.assertGreater(stats["video_count"], 0)
        self.assertGreater(stats["view_count"], 1_000_000_000)
        self.assertIn("channel_title", stats)

    def test_artist_top_videos(self):
        videos = self.yt.get_artist_top_videos("Burna Boy", max_results=3)
        self.assertGreaterEqual(len(videos), 1)
        v = videos[0]
        self.assertIn("video_id", v)
        self.assertIn("title", v)
        self.assertGreater(v["view_count"], 1_000_000)
        self.assertIn("milestone_badge", v)

    def test_artist_compare(self):
        cmp = self.yt.compare_artists_youtube("Wizkid", "Burna Boy")
        self.assertIn("artist1", cmp)
        self.assertIn("artist2", cmp)
        self.assertIn("deltas", cmp)
        self.assertGreater(cmp["deltas"]["view_difference"], 0)

    def test_african_youtube_leaderboard(self):
        board = self.yt.get_african_youtube_leaderboard()
        self.assertGreater(len(board), 5)
        self.assertEqual(board[0]["rank"], 1)
        self.assertGreaterEqual(board[0]["view_count"], board[1]["view_count"])

    def test_unified_cross_platform(self):
        unified = self.yt.get_unified_cross_platform_leaderboard()
        self.assertGreater(len(unified), 5)
        self.assertEqual(unified[0]["rank"], 1)
        self.assertGreater(unified[0]["total_combined_digital"], 10_000_000_000)

    def test_api_youtube_artist(self):
        resp = self.client.get("/api/youtube/artist?artist=Burna+Boy")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("video_count", data)
        self.assertGreater(data["video_count"], 0)

    def test_api_youtube_leaderboard(self):
        resp = self.client.get("/api/youtube/leaderboard")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsInstance(data, list)
        self.assertGreater(len(data), 0)

    def test_api_cross_platform_unified(self):
        resp = self.client.get("/api/cross-platform/unified")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIsInstance(data, list)
        self.assertEqual(data[0]["rank"], 1)

