import xml.etree.ElementTree as ET
import requests
from typing import List
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class ProductHuntScraper(BaseScraper):
    """
    Scrapes Product Hunt trending product launches via public Atom/RSS feed.
    Zero-cost, zero API key required.
    """
    FEED_URL = "https://www.producthunt.com/feed"
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 OpportunityRadar/1.0"
    }

    def __init__(self, limit: int = 12, track: str = "AI/Tech"):
        super().__init__(name="ProductHunt", track=track)
        self.limit = limit

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []

        try:
            resp = requests.get(self.FEED_URL, headers=self.DEFAULT_HEADERS, timeout=10)
            if resp.status_code != 200:
                logger.warning(f"Product Hunt feed returned HTTP {resp.status_code}")
                return []

            root = ET.fromstring(resp.content)
            atom_ns = "{http://www.w3.org/2005/Atom}"

            # Check Atom format (<entry>)
            entries = root.findall(f"{atom_ns}entry")
            if entries:
                for idx, entry in enumerate(entries[:self.limit]):
                    title_elem = entry.find(f"{atom_ns}title")
                    title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""

                    link_elem = entry.find(f"{atom_ns}link")
                    link = link_elem.attrib.get("href", "") if link_elem is not None else ""

                    content_elem = entry.find(f"{atom_ns}content") or entry.find(f"{atom_ns}summary")
                    desc = content_elem.text.strip() if content_elem is not None and content_elem.text else ""

                    clean_desc = desc[:800] if desc else "Product Hunt new product release."

                    signals.append(
                        RawSignal(
                            id=f"ph_{idx}_{abs(hash(title)) % 1000000}",
                            title=f"PH Launch: {title}",
                            body=clean_desc,
                            source="Product Hunt Feed",
                            url=link or "https://www.producthunt.com",
                            track=self.track,
                            metadata={"feed_title": title}
                        )
                    )
                return signals

            # Check RSS 2.0 format (<item>)
            channel = root.find("channel")
            items = channel.findall("item") if channel is not None else root.findall(".//item")
            for idx, item in enumerate(items[:self.limit]):
                title_elem = item.find("title")
                link_elem = item.find("link")
                desc_elem = item.find("description")

                title = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
                link = link_elem.text.strip() if link_elem is not None and link_elem.text else ""
                desc = desc_elem.text.strip() if desc_elem is not None and desc_elem.text else ""

                signals.append(
                    RawSignal(
                        id=f"ph_rss_{idx}_{abs(hash(title)) % 1000000}",
                        title=f"PH Launch: {title}",
                        body=desc[:800],
                        source="Product Hunt RSS",
                        url=link,
                        track=self.track,
                        metadata={"feed_title": title}
                    )
                )

        except Exception as e:
            logger.warning(f"Failed to fetch or parse Product Hunt feed: {e}")

        return signals
