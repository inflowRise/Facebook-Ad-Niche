import os
import unittest
from unittest.mock import MagicMock, patch

import requests

from config.constants import META_API_MEASURED_METADATA_KEY
from config.settings import Settings
from src.radar import OpportunityRadar
from src.scrapers.meta_ad_library import (
    MetaApiStatus,
    MetaAdLibraryChecker,
)


SECRET_TOKEN = "test-meta-access-token"
KEYWORD = "posture corrector"


def _response(status_code=200, payload=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


def _ad(
    ad_id="ad-1",
    page_id="page-1",
    page_name="Advertiser One",
    body="Improve your posture today",
    title="Posture support",
    start="2026-12-01T12:00:00+0000",
    stop=None,
    platforms=None,
):
    return {
        "id": ad_id,
        "page_id": page_id,
        "page_name": page_name,
        "ad_creative_bodies": [body],
        "ad_creative_link_titles": [title],
        "ad_delivery_start_time": start,
        "ad_delivery_stop_time": stop,
        "publisher_platforms": platforms or ["FACEBOOK", "INSTAGRAM"],
    }


class TestMetaAdLibraryChecker(unittest.TestCase):
    def _scraper(self, access_token=SECRET_TOKEN, **kwargs):
        return MetaAdLibraryChecker(
            seed_keywords=[KEYWORD],
            access_token=access_token,
            api_version="v27.0",
            **kwargs,
        )

    def test_missing_token_returns_public_link_only(self):
        with patch(
            "src.scrapers.meta_ad_library.settings.meta_access_token",
            None,
        ), patch("src.scrapers.meta_ad_library.requests.get") as mock_get:
            signal = self._scraper(access_token=None).fetch_signals()[0]

        self.assertEqual(signal.source, "Meta Ad Library Public")
        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.MISSING_CREDENTIALS.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])
        self.assertEqual(
            signal.metadata["measurement_status"], "public_link_only"
        )
        mock_get.assert_not_called()

    def test_successful_response_returns_measured_api_signal(self):
        response = _response(payload={"data": [_ad()]})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ) as mock_get:
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(signal.source, "Meta Ad Library API")
        self.assertTrue(signal.metadata[META_API_MEASURED_METADATA_KEY])
        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.SUCCESS_RESULTS.value,
        )
        self.assertEqual(signal.metadata["active_ads_sampled"], 1)
        self.assertEqual(signal.metadata["unique_advertisers"], 1)
        endpoint = mock_get.call_args.args[0]
        params = mock_get.call_args.kwargs["params"]
        self.assertEqual(
            endpoint,
            "https://graph.facebook.com/v27.0/ads_archive",
        )
        self.assertEqual(params["access_token"], SECRET_TOKEN)
        self.assertEqual(params["search_terms"], KEYWORD)
        self.assertEqual(params["ad_reached_countries"], "['US']")

    def test_empty_success_is_measured_but_not_low_competition_proof(self):
        response = _response(payload={"data": []})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertTrue(signal.metadata[META_API_MEASURED_METADATA_KEY])
        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.SUCCESS_ZERO.value,
        )
        self.assertEqual(signal.metadata["active_ads_sampled"], 0)
        self.assertIn("not proof of low competition", signal.body)

    def test_multiple_advertisers_are_counted(self):
        response = _response(
            payload={
                "data": [
                    _ad(ad_id="ad-1", page_id="page-1", page_name="A"),
                    _ad(ad_id="ad-2", page_id="page-2", page_name="B"),
                    _ad(ad_id="ad-3", page_id="page-1", page_name="A"),
                ]
            }
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(signal.metadata["active_ads_sampled"], 3)
        self.assertEqual(signal.metadata["unique_advertisers"], 2)
        self.assertEqual(signal.metadata["advertiser_names"], ["A", "B"])

    def test_creative_delivery_and_platform_information_is_extracted(self):
        response = _response(
            payload={
                "data": [
                    _ad(
                        body="First line\nsecond line",
                        title="A useful title",
                        start="2026-12-01T12:00:00+0000",
                        stop="2026-12-31T12:00:00+0000",
                        platforms=["FACEBOOK", "INSTAGRAM"],
                    )
                ]
            }
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        ad = signal.metadata["ads"][0]
        self.assertEqual(ad["ad_id"], "ad-1")
        self.assertEqual(ad["creative_text"], ["First line\nsecond line"])
        self.assertEqual(ad["creative_titles"], ["A useful title"])
        self.assertEqual(ad["delivery_start"], "2026-12-01T12:00:00+0000")
        self.assertEqual(ad["delivery_stop"], "2026-12-31T12:00:00+0000")
        self.assertEqual(ad["publisher_platforms"], ["FACEBOOK", "INSTAGRAM"])
        self.assertEqual(
            signal.metadata["publisher_platforms"],
            ["FACEBOOK", "INSTAGRAM"],
        )
        self.assertIn("First line second line", signal.metadata["sample_hooks"])

    def test_authentication_error_is_public_link_only(self):
        response = _response(
            status_code=401,
            payload={
                "error": {
                    "code": 190,
                    "message": "Invalid OAuth 2.0 Access Token",
                }
            },
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.AUTHENTICATION_ERROR.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_permission_error_is_public_link_only(self):
        response = _response(status_code=403, payload={"error": {"code": 10}})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.PERMISSION_ERROR.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_rate_limit_error_is_public_link_only(self):
        response = _response(status_code=429, payload={"error": {"code": 613}})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.RATE_LIMITED.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_network_timeout_is_public_link_only(self):
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            side_effect=requests.Timeout("timed out"),
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.NETWORK_TIMEOUT.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_malformed_json_is_public_link_only(self):
        response = _response()
        response.json.side_effect = ValueError("invalid json")
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.MALFORMED_RESPONSE.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_geographic_coverage_warning_is_explicit(self):
        response = _response(
            status_code=400,
            payload={
                "error": {
                    "code": 100,
                    "message": "Unsupported country for this request",
                }
            },
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper(country="BD").fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.GEOGRAPHIC_COVERAGE_ERROR.value,
        )
        self.assertTrue(signal.metadata["geographic_coverage_warning"])
        self.assertIn("commercial ads", signal.body)
        self.assertIn("not complete commercial advertising coverage", signal.body)

    def test_geographic_restriction_403_is_distinguished_from_permission(self):
        response = _response(
            status_code=403,
            payload={
                "error": {
                    "code": 10,
                    "message": "Country is not supported for this request",
                }
            },
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper(country="XX").fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.GEOGRAPHIC_COVERAGE_ERROR.value,
        )

    def test_public_only_signal_is_not_scored(self):
        with patch(
            "src.scrapers.meta_ad_library.settings.meta_access_token",
            None,
        ):
            signal = self._scraper(access_token=None).fetch_signals()[0]

        radar = OpportunityRadar(dry_run=True, mock_mode=True)
        self.assertEqual(radar.score_opportunities([signal]), [])

    def test_pagination_is_bounded_and_uses_cursor(self):
        first = _response(
            payload={
                "data": [_ad(ad_id="ad-1")],
                "paging": {"cursors": {"after": "cursor-1"}},
            }
        )
        second = _response(payload={"data": [_ad(ad_id="ad-2")]})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            side_effect=[first, second],
        ) as mock_get:
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(signal.metadata["active_ads_sampled"], 2)
        self.assertEqual(signal.metadata["api_pages_fetched"], 2)
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(
            mock_get.call_args_list[1].kwargs["params"]["after"],
            "cursor-1",
        )

    def test_unexpected_api_error_is_not_measured(self):
        response = _response(status_code=500, payload={"error": {"code": 1}})
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            return_value=response,
        ):
            signal = self._scraper().fetch_signals()[0]

        self.assertEqual(
            signal.metadata["api_status"],
            MetaApiStatus.API_ERROR.value,
        )
        self.assertFalse(signal.metadata[META_API_MEASURED_METADATA_KEY])

    def test_request_errors_never_log_access_token(self):
        error = requests.ConnectionError(
            f"failed request with access_token={SECRET_TOKEN}"
        )
        with patch(
            "src.scrapers.meta_ad_library.requests.get",
            side_effect=error,
        ), self.assertLogs(
            "OpportunityRadar.Scrapers",
            level="WARNING",
        ) as logs:
            self._scraper().fetch_signals()

        self.assertNotIn(SECRET_TOKEN, "\n".join(logs.output))

    def test_default_api_version_and_environment_override(self):
        with patch.dict(os.environ, {}, clear=True):
            default_settings = Settings()
        self.assertEqual(default_settings.meta_api_version, "v27.0")

        with patch.dict(
            os.environ,
            {"META_API_VERSION": "v26.0"},
            clear=True,
        ):
            override_settings = Settings()
        self.assertEqual(override_settings.meta_api_version, "v26.0")


if __name__ == "__main__":
    unittest.main()
