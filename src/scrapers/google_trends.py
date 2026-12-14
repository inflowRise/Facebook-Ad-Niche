import json
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Optional
import requests

from config.settings import settings
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class GoogleTrendsScraper(BaseScraper):
    """
    API-first Google Trends scraper:
    1. Uses SerpAPI Google Trends Trending Now API when SERPAPI_API_KEY is configured.
    2. Falls back cleanly to zero-cost Google Trends RSS feeds when unconfigured or rate-limited.
    """
    RSS_URLS = [
        "https://trends.google.com/trending/rss?geo={geo}",
        "https://trends.google.com/trends/trendingsearches/daily/rss?geo={geo}",
    ]
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OpportunityRadar/1.0"
    }

    def __init__(self, geo: str = "US", track: str = "Facebook Ads", limit: int = 15):
        super().__init__(name=f"GoogleTrends-{geo}", track=track)
        self.geo = geo
        self.limit = limit

    def _can_use_serpapi(self) -> bool:
        """Enforce daily SerpAPI search limit (default 5/day) using data/cache/serpapi_usage.json."""
        limit = settings.serpapi_daily_limit
        if limit <= 0:
            return False
        usage_file = settings.data_dir / "cache" / "serpapi_usage.json"
        today = datetime.utcnow().strftime("%Y-%m-%d")
        try:
            if usage_file.exists():
                data = json.loads(usage_file.read_text(encoding="utf-8"))
                if data.get("date") == today and int(data.get("count", 0)) >= limit:
                    logger.warning(f"SerpAPI daily limit ({limit}/day) reached. Falling back to Google Trends RSS.")
                    return False
        except Exception:
            pass
        return True

    def _record_serpapi_usage(self) -> None:
        usage_file = settings.data_dir / "cache" / "serpapi_usage.json"
        usage_file.parent.mkdir(parents=True, exist_ok=True)
        today = datetime.utcnow().strftime("%Y-%m-%d")
        count = 1
        try:
            if usage_file.exists():
                data = json.loads(usage_file.read_text(encoding="utf-8"))
                if data.get("date") == today:
                    count = int(data.get("count", 0)) + 1
            usage_file.write_text(json.dumps({"date": today, "count": count}, indent=2), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Failed to record SerpAPI usage: {e}")

    def _fetch_serpapi_trends(self) -> Optional[List[RawSignal]]:
        if not settings.serpapi_api_key:
            return None
        if not self._can_use_serpapi():
            return None

        try:
            self._record_serpapi_usage()
            resp = requests.get(
                "https://serpapi.com/search.json",
                params={
                    "engine": "google_trends_trending_now",
                    "geo": self.geo,
                    "api_key": settings.serpapi_api_key,
                },
                timeout=10,
            )
            if resp.status_code != 200:
                logger.warning(f"SerpAPI Google Trends returned HTTP {resp.status_code}. Falling back to RSS.")
                return None

            data = resp.json()
            searches = data.get("trending_searches", [])[: self.limit]
            signals: List[RawSignal] = []
            for item in searches:
                query = (item.get("query") or "").strip()
                if not query:
                    continue
                traffic = item.get("search_volume") or "N/A"
                increase_pct = item.get("increase_percentage")
                link = item.get("serpapi_google_trends_link") or f"https://trends.google.com/trends/explore?q={query}"
                body = f"Google Trends API (Geo: {self.geo}) - Search Volume: {traffic}."
                if increase_pct is not None:
                    body += f" Growth: +{increase_pct}%."

                signals.append(
                    RawSignal(
                        id=f"gtrends_{self.geo}_{query.replace(' ', '_').lower()}",
                        title=f"Trending Search: {query}",
                        body=body,
                        source="Google Trends API",
                        url=link,
                        track=self.track,
                        source_role="demand_signal",
                        intent_tags=["trending_demand", "search_spike"],
                        engagement_velocity={
                            "approx_traffic": traffic,
                            "increase_percentage": increase_pct,
                            "geo": self.geo,
                            "api_backed": True,
                        },
                        metadata={
                            "approx_traffic": traffic,
                            "geo": self.geo,
                            "query": query,
                        },
                    )
                )
            return signals
        except Exception as e:
            logger.warning(f"SerpAPI Google Trends error: {e}. Falling back to RSS.")
            return None

    def fetch_signals(self) -> List[RawSignal]:
        # 1. API-first if SERPAPI_API_KEY is configured
        api_signals = self._fetch_serpapi_trends()
        if api_signals is not None:
            return api_signals

        # 2. Zero-cost RSS fallback
        signals: List[RawSignal] = []
        xml_content = None

        for url_tpl in self.RSS_URLS:
            url = url_tpl.format(geo=self.geo)
            try:
                resp = requests.get(url, headers=self.DEFAULT_HEADERS, timeout=10)
                if resp.status_code == 200 and "<rss" in resp.text:
                    xml_content = resp.content
                    break
            except Exception as e:
                logger.warning(f"Failed to fetch Google Trends from {url}: {e}")

        if not xml_content:
            logger.warning("Could not fetch Google Trends RSS from any endpoint.")
            return []

        try:
            root = ET.fromstring(xml_content)
            channel = root.find("channel")
            if channel is None:
                return []

            ns = {"ht": "https://trends.google.com/trending/rss"}

            count = 0
            for item in channel.findall("item"):
                if count >= self.limit:
                    break

                title_elem = item.find("title")
                title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""

                link_elem = item.find("link")
                link = link_elem.text.strip() if link_elem is not None and link_elem.text else f"https://trends.google.com/trends/explore?q={title}"

                traffic_elem = item.find("ht:approx_traffic", ns)
                if traffic_elem is None:
                    traffic_elem = item.find("{https://trends.google.com/trending/rss}approx_traffic")
                traffic = traffic_elem.text.strip() if traffic_elem is not None and traffic_elem.text else "N/A"

                desc_elem = item.find("description")
                desc = desc_elem.text.strip() if desc_elem is not None and desc_elem.text else ""

                news_snippet = ""
                news_items = item.findall("ht:news_item", ns) or item.findall("{https://trends.google.com/trending/rss}news_item")
                for news in news_items:
                    snippet_elem = news.find("ht:news_item_snippet", ns) or news.find("{https://trends.google.com/trending/rss}news_item_snippet")
                    if snippet_elem is not None and snippet_elem.text:
                        news_snippet += f"News: {snippet_elem.text.strip()} "

                body = f"Google Trends (Geo: {self.geo}) - Search Volume: {traffic}. {desc} {news_snippet}".strip()

                signal_id = f"gtrends_{self.geo}_{title.replace(' ', '_').lower()}"
                signals.append(
                    RawSignal(
                        id=signal_id,
                        title=f"Trending Search: {title}",
                        body=body,
                        source="Google Trends RSS",
                        url=link,
                        track=self.track,
                        source_role="demand_signal",
                        intent_tags=["trending_demand", "search_spike"],
                        engagement_velocity={
                            "approx_traffic": traffic,
                            "geo": self.geo,
                            "api_backed": False,
                        },
                        metadata={
                            "approx_traffic": traffic,
                            "geo": self.geo,
                            "query": title,
                        },
                    )
                )
                count += 1

        except Exception as e:
            logger.error(f"Failed to parse Google Trends XML: {e}", exc_info=True)

        return signals
