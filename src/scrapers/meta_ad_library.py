import urllib.parse
from typing import List, Dict, Any, Optional
import requests
from http import HTTPStatus

from config.constants import (
    DEFAULT_COUNTRY_CODE,
    DEFAULT_META_AD_LIBRARY_SEED_KEYWORDS,
    SOURCE_ROLE_SATURATION_CHECK,
    TRACK_LABEL_FACEBOOK_ADS,
)
from config.settings import settings
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class MetaAdLibraryChecker(BaseScraper):
    """
    API-first Meta Ad Library integration.
    Uses the official Meta Graph API `ads_archive` endpoint when META_ACCESS_TOKEN is configured,
    and falls back cleanly to verified public Ad Library deep-links when unconfigured, rate-limited,
    or restricted.
    """
    DEFAULT_NICHES = list(DEFAULT_META_AD_LIBRARY_SEED_KEYWORDS)
    AD_LIBRARY_URL_TEMPLATE = (
        "https://www.facebook.com/ads/library/?"
        "active_status=active&ad_type=all&country={country}"
        "&q={encoded_query}&search_type=keyword_unordered"
    )
    ADS_ARCHIVE_URL_TEMPLATE = (
        "https://graph.facebook.com/{api_version}/ads_archive"
    )
    ADS_ARCHIVE_FIELDS = (
        "id,page_id,page_name,ad_creative_bodies,"
        "ad_creative_link_titles,ad_delivery_start_time,publisher_platforms"
    )
    ACTIVE_AD_STATUS = "ACTIVE"
    ALL_AD_TYPES = "ALL"
    ADS_ARCHIVE_RESULT_LIMIT = 25
    SAMPLE_HOOK_LIMIT = 3
    MAX_SAMPLE_HOOK_CHARS = 140
    REQUEST_TIMEOUT_SECONDS = 10
    SOURCE_API = "Meta Ad Library API"
    SOURCE_PUBLIC = "Meta Ad Library Public"
    INTENT_TAGS = [SOURCE_ROLE_SATURATION_CHECK, "competitor_ads", "ad_library"]
    FALLBACK_HTTP_STATUSES = (
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.TOO_MANY_REQUESTS,
    )

    def __init__(
        self,
        seed_keywords: Optional[List[str]] = None,
        track: str = TRACK_LABEL_FACEBOOK_ADS,
        country: str = DEFAULT_COUNTRY_CODE,
        access_token: Optional[str] = None,
        api_version: Optional[str] = None,
    ):
        super().__init__(name="MetaAdLibrary", track=track)
        self.keywords = seed_keywords or self.DEFAULT_NICHES
        self.country = country
        self.access_token = access_token or settings.meta_access_token
        self.api_version = api_version or settings.meta_api_version

    @staticmethod
    def build_ad_library_url(
        keyword: str, country: str = DEFAULT_COUNTRY_CODE
    ) -> str:
        encoded_query = urllib.parse.quote_plus(keyword)
        return MetaAdLibraryChecker.AD_LIBRARY_URL_TEMPLATE.format(
            country=country,
            encoded_query=encoded_query,
        )

    def _query_ads_archive_api(self, keyword: str) -> Optional[Dict[str, Any]]:
        """Query Meta Graph API ads_archive for active ads matching keyword."""
        if not self.access_token:
            return None

        endpoint = self.ADS_ARCHIVE_URL_TEMPLATE.format(
            api_version=self.api_version
        )
        params = {
            "access_token": self.access_token,
            "search_terms": keyword,
            "ad_reached_countries": f"['{self.country}']",
            "ad_active_status": self.ACTIVE_AD_STATUS,
            "ad_type": self.ALL_AD_TYPES,
            "fields": self.ADS_ARCHIVE_FIELDS,
            "limit": self.ADS_ARCHIVE_RESULT_LIMIT,
        }
        try:
            resp = requests.get(endpoint, params=params, timeout=self.REQUEST_TIMEOUT_SECONDS)
            if resp.status_code == HTTPStatus.OK:
                payload = resp.json()
                ads = payload.get("data", [])
                pages = {ad.get("page_name") or ad.get("page_id") for ad in ads if ad.get("page_name") or ad.get("page_id")}
                sample_hooks: List[str] = []
                for ad in ads[: self.SAMPLE_HOOK_LIMIT]:
                    bodies = ad.get("ad_creative_bodies") or []
                    if bodies and isinstance(bodies, list):
                        sample_hooks.append(bodies[0][: self.MAX_SAMPLE_HOOK_CHARS].replace("\n", " "))
                return {
                    "active_ads_sampled": len(ads),
                    "unique_advertisers": len(pages),
                    "sample_hooks": sample_hooks,
                }
            elif resp.status_code in self.FALLBACK_HTTP_STATUSES:
                logger.warning(
                    f"Meta ads_archive API returned HTTP {resp.status_code} for '{keyword}'. "
                    "Falling back to public Ad Library link."
                )
                return None
            else:
                logger.warning(f"Meta ads_archive API unexpected HTTP {resp.status_code} for '{keyword}'.")
                return None
        except Exception as e:
            logger.warning(f"Meta ads_archive API request failed for '{keyword}': {e}")
            return None

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []
        api_enabled = bool(self.access_token)
        if api_enabled:
            logger.info("MetaAdLibrary: META_ACCESS_TOKEN detected, using ads_archive API-first.")
        else:
            logger.info("MetaAdLibrary: META_ACCESS_TOKEN not set, using public Ad Library deep-links.")

        for kw in self.keywords:
            ad_url = self.build_ad_library_url(kw, country=self.country)
            signal_id = f"meta_adlib_{kw.replace(' ', '_').lower()}"
            api_data = self._query_ads_archive_api(kw) if api_enabled else None

            if api_data is not None:
                ads_count = api_data["active_ads_sampled"]
                advertisers = api_data["unique_advertisers"]
                hooks_text = " | ".join(api_data["sample_hooks"]) if api_data["sample_hooks"] else "No creative text returned."
                body = (
                    f"Meta Ad Library API ({self.country}): {ads_count} active ads sampled across "
                    f"{advertisers} unique advertisers for '{kw}'. Sample hooks: {hooks_text}"
                )
                source_label = self.SOURCE_API
                velocity = {
                    "active_ads_sampled": ads_count,
                    "unique_advertisers": advertisers,
                    "api_backed": True,
                }
            else:
                body = (
                    f"Target niche keyword: '{kw}'. Direct link to inspect all active competing creatives, "
                    f"hooks, angles, and active ad count across {self.country} in Meta Ad Library."
                )
                source_label = self.SOURCE_PUBLIC
                velocity = {
                    "active_ads_sampled": None,
                    "unique_advertisers": None,
                    "api_backed": False,
                }

            signals.append(
                RawSignal(
                    id=signal_id,
                    title=f"Meta Ad Library Niche Check: '{kw}'",
                    body=body,
                    source=source_label,
                    url=ad_url,
                    track=self.track,
                    source_role=SOURCE_ROLE_SATURATION_CHECK,
                    intent_tags=list(self.INTENT_TAGS),
                    engagement_velocity=velocity,
                    metadata={
                        "keyword": kw,
                        "ad_library_url": ad_url,
                        "country": self.country,
                    },
                )
            )

        return signals
