import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from src.scrapers.wikipedia_pageviews import WikipediaPageviewsScraper

TODAY = date(2026, 12, 17)
WINDOW_END = TODAY - timedelta(days=WikipediaPageviewsScraper.DATA_LAG_DAYS)
TOTAL_DAYS = (
    WikipediaPageviewsScraper.RECENT_WINDOW_DAYS
    + WikipediaPageviewsScraper.BASELINE_WINDOW_DAYS
)
WINDOW_START = WINDOW_END - timedelta(days=TOTAL_DAYS - 1)


def _response(status, baseline_views, recent_views):
    resp = MagicMock()
    resp.status_code = status
    items = []
    for offset in range(TOTAL_DAYS):
        day = WINDOW_START + timedelta(days=offset)
        in_recent = offset >= WikipediaPageviewsScraper.BASELINE_WINDOW_DAYS
        items.append(
            {
                "timestamp": day.strftime("%Y%m%d") + "00",
                "views": recent_views if in_recent else baseline_views,
            }
        )
    resp.json.return_value = {"items": items}
    return resp


class TestWikipediaPageviewsScraper(unittest.TestCase):
    def _run(self, responses, articles):
        scraper = WikipediaPageviewsScraper(
            seed_articles=articles, limit=5, today=TODAY
        )
        with patch(
            "src.scrapers.wikipedia_pageviews.requests.get", side_effect=responses
        ) as mock_get:
            signals = scraper.fetch_signals()
        return signals, mock_get

    def test_rising_article_becomes_demand_signal(self):
        signals, mock_get = self._run(
            [_response(200, 100, 200)], ["Air_purifier"]
        )
        self.assertEqual(len(signals), 1)
        signal = signals[0]
        self.assertEqual(signal.id, "wikipedia_en.wikipedia_air_purifier")
        self.assertEqual(signal.source_role, "demand_signal")
        self.assertEqual(signal.track, "Facebook Ads")
        self.assertEqual(signal.engagement_velocity["growth_ratio"], 2.0)
        self.assertIn("Air purifier", signal.title)
        called_url = mock_get.call_args[0][0]
        self.assertIn("/Air_purifier/daily/", called_url)
        self.assertTrue(called_url.endswith(WINDOW_END.strftime("%Y%m%d")))

    def test_flat_low_and_missing_articles_are_skipped(self):
        missing = MagicMock()
        missing.status_code = 404
        signals, _ = self._run(
            [
                _response(200, 100, 105),  # flat: below growth ratio
                _response(200, 5, 20),  # growing but below min daily views
                missing,  # article not found
            ],
            ["Flat", "Tiny", "Missing"],
        )
        self.assertEqual(signals, [])

    def test_signals_sorted_by_growth_and_limited(self):
        scraper = WikipediaPageviewsScraper(
            seed_articles=["A", "B"], limit=1, today=TODAY
        )
        with patch(
            "src.scrapers.wikipedia_pageviews.requests.get",
            side_effect=[_response(200, 100, 150), _response(200, 100, 300)],
        ):
            signals = scraper.fetch_signals()
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0].metadata["article"], "B")


if __name__ == "__main__":
    unittest.main()
