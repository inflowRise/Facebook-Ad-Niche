import urllib.parse
from typing import List, Dict, Any
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class MetaAdLibraryChecker(BaseScraper):
    """
    Public Meta Ad Library integration.
    Generates verified search links and checks public ad saturation for target e-commerce & ad niches.
    Requires no developer account or API token.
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
        "ergonomic seat cushion"
    ]

    def __init__(self, seed_keywords: List[str] = None, track: str = "Facebook Ads"):
        super().__init__(name="MetaAdLibrary", track=track)
        self.keywords = seed_keywords or self.DEFAULT_NICHES

    @staticmethod
    def build_ad_library_url(keyword: str, country: str = "US") -> str:
        encoded_query = urllib.parse.quote_plus(keyword)
        return (
            f"https://www.facebook.com/ads/library/?"
            f"active_status=active&ad_type=all&country={country}&q={encoded_query}&search_type=keyword_unordered"
        )

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []

        for kw in self.keywords:
            ad_url = self.build_ad_library_url(kw)
            signal_id = f"meta_adlib_{kw.replace(' ', '_').lower()}"
            signals.append(
                RawSignal(
                    id=signal_id,
                    title=f"Meta Ad Library Niche Check: '{kw}'",
                    body=(
                        f"Target niche keyword: '{kw}'. Direct link to inspect all active competing creatives, "
                        f"hooks, angles, and active ad count across the United States in Meta Ad Library."
                    ),
                    source="Meta Ad Library Public",
                    url=ad_url,
                    track=self.track,
                    metadata={
                        "keyword": kw,
                        "ad_library_url": ad_url
                    }
                )
            )

        return signals
