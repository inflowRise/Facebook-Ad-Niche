import urllib.parse
from typing import List, Dict, Any, Optional
import requests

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
    DEFAULT_NICHES = [
        "pain relief patch",
        "posture corrector",
        "mushroom coffee alternative",
        "portable air purifier",
        "smart pet feeder",
        "red light therapy mask",
        "sleep mouth tape",
        "heatless hair curler",
        "magnesium glycinate supplement",
        "ergonomic seat cushion",
    ]

    def __init__(
        self,
        seed_keywords: Optional[List[str]] = None,
        track: str = "Facebook Ads",
        country: str = "US",
        access_token: Optional[str] = None,
        api_version: Optional[str] = None,
    ):
        super().__init__(name="MetaAdLibrary", track=track)
        self.keywords = seed_keywords or self.DEFAULT_NICHES
        self.country = country
        self.access_token = access_token or settings.meta_access_token
        self.api_version = api_version or settings.meta_api_version

    @staticmethod
    def build_ad_library_url(keyword: str, country: str = "US") -> str:
        encoded_query = urllib.parse.quote_plus(keyword)
        return (
            f"https://www.facebook.com/ads/library/?"
            f"active_status=active&ad_type=all&country={country}&q={encoded_query}&search_type=keyword_unordered"
        )

    def _query_ads_archive_api(self, keyword: str) -> Optional[Dict[str, Any]]:
        """Query Meta Graph API ads_archive for active ads matching keyword."""
        if not self.access_token:
            return None

        endpoint = f"https://graph.facebook.com/{self.api_version}/ads_archive"
        params = {
            "access_token": self.access_token,
            "search_terms": keyword,
            "ad_reached_countries": f"['{self.country}']",
            "ad_active_status": "ACTIVE",
            "ad_type": "ALL",
            "fields": "id,page_id,page_name,ad_creative_bodies,ad_creative_link_titles,ad_delivery_start_time,publisher_platforms",
            "limit": 25,
        }
        try:
            resp = requests.get(endpoint, params=params, timeout=10)
            if resp.status_code == 200:
                payload = resp.json()
                ads = payload.get("data", [])
                pages = {ad.get("page_name") or ad.get("page_id") for ad in ads if ad.get("page_name") or ad.get("page_id")}
                sample_hooks: List[str] = []
                for ad in ads[:3]:
                    bodies = ad.get("ad_creative_bodies") or []
                    if bodies and isinstance(bodies, list):
                        sample_hooks.append(bodies[0][:140].replace("\n", " "))
                return {
                    "active_ads_sampled": len(ads),
                    "unique_advertisers": len(pages),
                    "sample_hooks": sample_hooks,
                }
            elif resp.status_code in (400, 401, 403, 429):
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
                source_label = "Meta Ad Library API"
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
                source_label = "Meta Ad Library Public"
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
                    source_role="saturation_check",
                    intent_tags=["saturation_check", "competitor_ads", "ad_library"],
                    engagement_velocity=velocity,
                    metadata={
                        "keyword": kw,
                        "ad_library_url": ad_url,
                        "country": self.country,
                    },
                )
            )

        return signals
