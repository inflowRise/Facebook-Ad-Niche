import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from config.constants import ISO_DATE_FORMAT
from src.cache import STRUCTURED_ENTRY_FIELDS, SignalStateCache
from src.models import RawSignal
from src.scrapers.product_hunt import ProductHuntScraper


def make_signal(signal_id="hn_1", title="A title that must not be cached"):
    return RawSignal(
        id=signal_id,
        title=title,
        body="Noisy scraped body text that must not be cached.",
        source="Hacker News",
        url="https://example.com/noisy-url",
        track="AI/Tech",
    )


class SignalCacheTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cache_path = Path(self.tmp.name) / "signal_state.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_stores_structured_metadata_only(self):
        cache = SignalStateCache(cache_path=self.cache_path)
        cache.update_and_deduplicate([make_signal()])

        stored = json.loads(self.cache_path.read_text(encoding="utf-8"))
        self.assertEqual(list(stored), ["hn_1"])
        entry = stored["hn_1"]
        self.assertLessEqual(set(entry), set(STRUCTURED_ENTRY_FIELDS))
        self.assertNotIn("title", entry)
        self.assertNotIn("body", entry)
        self.assertNotIn("url", entry)

    def test_drops_noisy_and_malformed_entries_on_load(self):
        today = date.today().strftime(ISO_DATE_FORMAT)
        self.cache_path.write_text(
            json.dumps(
                {
                    "good": {
                        "first_seen": today,
                        "last_seen": today,
                        "seen_count": 3,
                        "track": "AI/Tech",
                        "source": "Hacker News",
                        "body": "noisy",
                        "metadata": {"raw": "scrape"},
                    },
                    "bad_dates": {"first_seen": "not-a-date", "last_seen": today},
                    "not_a_dict": "noise",
                }
            ),
            encoding="utf-8",
        )

        cache = SignalStateCache(cache_path=self.cache_path)

        self.assertEqual(list(cache.state), ["good"])
        self.assertLessEqual(
            set(cache.state["good"]), set(STRUCTURED_ENTRY_FIELDS)
        )

    def test_prunes_stale_entries_and_enforces_cap(self):
        today = date.today()
        stale = (today - timedelta(days=120)).strftime(ISO_DATE_FORMAT)
        recent = (today - timedelta(days=1)).strftime(ISO_DATE_FORMAT)
        self.cache_path.write_text(
            json.dumps(
                {
                    "stale": {
                        "first_seen": stale,
                        "last_seen": stale,
                        "seen_count": 1,
                    },
                    "recent_a": {
                        "first_seen": recent,
                        "last_seen": recent,
                        "seen_count": 1,
                    },
                    "recent_b": {
                        "first_seen": recent,
                        "last_seen": recent,
                        "seen_count": 1,
                    },
                }
            ),
            encoding="utf-8",
        )

        cache = SignalStateCache(
            cache_path=self.cache_path, retention_days=90, max_entries=2
        )
        cache.update_and_deduplicate([make_signal("hn_new")])

        self.assertNotIn("stale", cache.state)
        self.assertLessEqual(len(cache.state), 2)
        self.assertIn("hn_new", cache.state)

    def test_seen_count_and_momentum_survive_reload(self):
        SignalStateCache(cache_path=self.cache_path).update_and_deduplicate(
            [make_signal()]
        )
        signal = make_signal()
        SignalStateCache(cache_path=self.cache_path).update_and_deduplicate(
            [signal]
        )

        self.assertEqual(signal.engagement_velocity["seen_count"], 2)
        self.assertEqual(signal.engagement_velocity["momentum"], "rising")

    def test_product_hunt_id_is_stable(self):
        first = ProductHuntScraper.signal_id("Some Launch", "https://example.com")
        second = ProductHuntScraper.signal_id("Some Launch", "https://example.com")
        other = ProductHuntScraper.signal_id("Other Launch", "https://example.com")

        self.assertEqual(first, second)
        self.assertNotEqual(first, other)


if __name__ == "__main__":
    unittest.main()
