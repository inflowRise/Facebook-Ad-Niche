"""Regression tests for named settings/constants.

These tests pin the behavior-preserving cleanup: defaults still resolve to
the same operational values, but through named settings/constants rather
than scattered literals.
"""

import os
import unittest
from unittest.mock import patch

from config.constants import (
    ALL_TRACKS,
    DEFAULT_FACEBOOK_ADS_SUBREDDITS,
    DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
    DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET,
    TRACK_AI_TECH,
    TRACK_FACEBOOK_ADS,
    TRACK_LABEL_AI_TECH,
    TRACK_LABEL_FACEBOOK_ADS,
)
from config.settings import Settings
from src.models import Opportunity
from src.sheets.base import resolve_worksheet_for_track


class NamedValuesTests(unittest.TestCase):
    def test_default_tracks_and_source_selection(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()

        self.assertEqual(settings.tracks, list(ALL_TRACKS))
        self.assertEqual(
            settings.facebook_ads_subreddits,
            list(DEFAULT_FACEBOOK_ADS_SUBREDDITS),
        )
        self.assertEqual(settings.reddit_posts_per_subreddit, 8)
        self.assertEqual(settings.google_trends_geo, "US")
        self.assertEqual(settings.google_trends_signal_limit, 10)
        self.assertEqual(settings.hacker_news_signal_limit, 10)
        self.assertEqual(settings.product_hunt_signal_limit, 8)
        self.assertEqual(settings.github_trending_signal_limit, 8)
        self.assertEqual(settings.meta_ad_library_country, "US")
        self.assertEqual(len(settings.meta_ad_library_seed_keywords), 10)
        self.assertEqual(settings.wikipedia_project, "en.wikipedia")
        self.assertEqual(settings.wikipedia_signal_limit, 8)
        self.assertEqual(len(settings.wikipedia_seed_articles), 8)
        self.assertIsNone(settings.youtube_api_key)
        self.assertEqual(settings.youtube_signal_limit, 10)
        self.assertEqual(settings.youtube_results_per_keyword, 2)
        self.assertEqual(settings.youtube_lookback_days, 14)
        self.assertEqual(settings.youtube_region_code, "US")
        self.assertEqual(
            settings.youtube_seed_keywords,
            settings.meta_ad_library_seed_keywords,
        )

    def test_empty_environment_values_do_not_override_defaults(self):
        env = {
            "GOOGLE_SHEET_WORKSHEET": "",
            "GOOGLE_SHEET_FACEBOOK_WORKSHEET": "",
            "GOOGLE_SHEET_TECH_WORKSHEET": "",
            "SMTP_HOST": "",
            "SMTP_PORT": "",
            "MIN_NET_SCORE_ALERT": "",
            "MAX_OPPORTUNITIES_PER_RUN": "",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings()

        self.assertEqual(
            settings.google_sheet_worksheet,
            DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
        )
        self.assertEqual(
            settings.google_sheet_facebook_worksheet,
            DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
        )
        self.assertEqual(
            settings.google_sheet_tech_worksheet,
            DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET,
        )
        self.assertEqual(settings.smtp_host, "smtp.gmail.com")
        self.assertEqual(settings.smtp_port, 587)
        self.assertEqual(settings.min_net_score_alert, 5.0)
        self.assertEqual(settings.max_opportunities_per_run, 15)

    def test_google_sheet_id_has_no_public_default(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()
        self.assertIsNone(settings.google_sheet_id)

        with patch.dict(os.environ, {"GOOGLE_SHEET_ID": ""}, clear=True):
            settings = Settings()
        self.assertIsNone(settings.google_sheet_id)

        with patch.dict(
            os.environ, {"GOOGLE_SHEET_ID": "example-sheet-id"}, clear=True
        ):
            settings = Settings()
        self.assertEqual(settings.google_sheet_id, "example-sheet-id")

    def test_source_selection_can_be_overridden_by_environment(self):
        env = {
            "FACEBOOK_ADS_SUBREDDITS": "ExampleAds, PPC",
            "GOOGLE_TRENDS_GEO": "BD",
            "META_AD_LIBRARY_SEED_KEYWORDS": "one niche, another niche",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = Settings()

        self.assertEqual(settings.facebook_ads_subreddits, ["ExampleAds", "PPC"])
        self.assertEqual(settings.google_trends_geo, "BD")
        self.assertEqual(
            settings.meta_ad_library_seed_keywords,
            ["one niche", "another niche"],
        )

    def test_track_labels_route_to_named_worksheets(self):
        self.assertEqual(
            resolve_worksheet_for_track(TRACK_LABEL_FACEBOOK_ADS),
            DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
        )
        self.assertEqual(
            resolve_worksheet_for_track(TRACK_FACEBOOK_ADS),
            DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
        )
        self.assertEqual(
            resolve_worksheet_for_track(TRACK_LABEL_AI_TECH),
            DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET,
        )
        self.assertEqual(
            resolve_worksheet_for_track(TRACK_AI_TECH),
            DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET,
        )

    def test_net_score_formula_unchanged(self):
        self.assertEqual(Opportunity.calculate_net_score(9, 4), 8.9)
        self.assertEqual(Opportunity.calculate_net_score(9, 2), 10.0)
        self.assertEqual(Opportunity.calculate_net_score(1, 10), 1.0)


if __name__ == "__main__":
    unittest.main()
