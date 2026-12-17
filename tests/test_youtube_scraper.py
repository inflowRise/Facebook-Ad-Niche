import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import requests

from src.scrapers.youtube_trends import YouTubeTrendScraper

NOW = datetime(2026, 12, 17, 12, 0, 0, tzinfo=timezone.utc)
SECRET_KEY = "test-secret-key-value"


def _ok(payload):
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = payload
    return resp


def _search_item(video_id, published="2026-12-10T12:00:00Z"):
    return {
        "id": {"videoId": video_id},
        "snippet": {
            "title": f"Video {video_id}",
            "channelTitle": "Chan",
            "publishedAt": published,
        },
    }


class TestYouTubeTrendScraper(unittest.TestCase):
    def _scraper(self, key=SECRET_KEY, **kwargs):
        return YouTubeTrendScraper(
            api_key=key, seed_keywords=["posture corrector"], now=NOW, **kwargs
        )

    def test_dormant_without_api_key(self):
        with patch("src.scrapers.youtube_trends.requests.get") as mock_get:
            signals = self._scraper(key=None).fetch_signals()
        self.assertEqual(signals, [])
        mock_get.assert_not_called()

    def test_builds_signal_with_views_per_day(self):
        search = _ok({"items": [_search_item("vid1")]})
        stats = _ok(
            {
                "items": [
                    {
                        "id": "vid1",
                        "statistics": {
                            "viewCount": "7000",
                            "likeCount": "300",
                            "commentCount": "20",
                        },
                    }
                ]
            }
        )
        with patch(
            "src.scrapers.youtube_trends.requests.get", side_effect=[search, stats]
        ):
            signals = self._scraper().fetch_signals()
        self.assertEqual(len(signals), 1)
        signal = signals[0]
        self.assertEqual(signal.id, "youtube_vid1")
        self.assertEqual(signal.engagement_velocity["views_per_day"], 1000)
        self.assertEqual(signal.source_role, "demand_signal")
        self.assertEqual(signal.url, "https://www.youtube.com/watch?v=vid1")

    def test_quota_error_stops_source_without_raising(self):
        quota = MagicMock()
        quota.status_code = 403
        quota.json.return_value = {"error": {"errors": [{"reason": "quotaExceeded"}]}}
        with patch(
            "src.scrapers.youtube_trends.requests.get", return_value=quota
        ):
            signals = self._scraper().fetch_signals()
        self.assertEqual(signals, [])

    def test_request_errors_never_log_the_api_key(self):
        error = requests.ConnectionError(f"failed for url ...key={SECRET_KEY}")
        with patch(
            "src.scrapers.youtube_trends.requests.get", side_effect=error
        ), self.assertLogs("OpportunityRadar.Scrapers", level="WARNING") as logs:
            self._scraper().fetch_signals()
        self.assertNotIn(SECRET_KEY, "\n".join(logs.output))


if __name__ == "__main__":
    unittest.main()
