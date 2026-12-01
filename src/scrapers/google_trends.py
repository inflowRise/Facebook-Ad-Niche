import xml.etree.ElementTree as ET
import requests
from typing import List
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class GoogleTrendsScraper(BaseScraper):
    RSS_URLS = [
        "https://trends.google.com/trending/rss?geo=US",
        "https://trends.google.com/trends/trendingsearches/daily/rss?geo=US"
    ]
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) OpportunityRadar/1.0"
    }

    def __init__(self, geo: str = "US", track: str = "Facebook Ads", limit: int = 15):
        super().__init__(name=f"GoogleTrends-{geo}", track=track)
        self.geo = geo
        self.limit = limit

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []
        xml_content = None

        for url in self.RSS_URLS:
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

            # Namespaces often used in Google Trends RSS
            ns = {
                "ht": "https://trends.google.com/trending/rss"
            }

            count = 0
            for item in channel.findall("item"):
                if count >= self.limit:
                    break

                title_elem = item.find("title")
                title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
                
                link_elem = item.find("link")
                link = link_elem.text.strip() if link_elem is not None and link_elem.text else f"https://trends.google.com/trends/explore?q={title}"

                # Approx traffic if present
                traffic_elem = item.find("ht:approx_traffic", ns)
                if traffic_elem is None:
                    traffic_elem = item.find("{https://trends.google.com/trending/rss}approx_traffic")
                traffic = traffic_elem.text.strip() if traffic_elem is not None and traffic_elem.text else "N/A"

                desc_elem = item.find("description")
                desc = desc_elem.text.strip() if desc_elem is not None and desc_elem.text else ""

                # News headline if available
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
                        metadata={
                            "approx_traffic": traffic,
                            "geo": self.geo,
                            "query": title
                        }
                    )
                )
                count += 1

        except Exception as e:
            logger.error(f"Failed to parse Google Trends XML: {e}", exc_info=True)

        return signals
