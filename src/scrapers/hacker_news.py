import requests
from typing import List
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class HackerNewsScraper(BaseScraper):
    TOP_STORIES_URL = "https://hacker-news.firebaseio.com/v0/topstories.json"
    SHOW_STORIES_URL = "https://hacker-news.firebaseio.com/v0/showstories.json"
    ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{item_id}.json"

    def __init__(self, limit: int = 15, track: str = "AI/Tech"):
        super().__init__(name="HackerNews", track=track)
        self.limit = limit

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []

        try:
            # We mix top stories and Show HN (new launches)
            top_ids = []
            try:
                r1 = requests.get(self.TOP_STORIES_URL, timeout=8)
                if r1.status_code == 200:
                    top_ids.extend(r1.json()[: self.limit // 2])
            except Exception as e:
                logger.warning(f"Failed to fetch HN top stories: {e}")

            try:
                r2 = requests.get(self.SHOW_STORIES_URL, timeout=8)
                if r2.status_code == 200:
                    top_ids.extend(r2.json()[: self.limit // 2])
            except Exception as e:
                logger.warning(f"Failed to fetch HN show stories: {e}")

            for item_id in top_ids[:self.limit]:
                try:
                    resp = requests.get(self.ITEM_URL.format(item_id=item_id), timeout=5)
                    if resp.status_code != 200:
                        continue
                    data = resp.json()
                    if not data or data.get("type") != "story":
                        continue

                    title = data.get("title", "").strip()
                    url = data.get("url") or f"https://news.ycombinator.com/item?id={item_id}"
                    score = data.get("score", 0)
                    descendants = data.get("descendants", 0)

                    body = f"Hacker News story with {score} points and {descendants} comments. Discussion: https://news.ycombinator.com/item?id={item_id}"

                    signals.append(
                        RawSignal(
                            id=f"hn_{item_id}",
                            title=title,
                            body=body,
                            source="Hacker News",
                            url=url,
                            track=self.track,
                            metadata={
                                "hn_score": score,
                                "comments": descendants,
                                "hn_discussion_url": f"https://news.ycombinator.com/item?id={item_id}"
                            }
                        )
                    )
                except Exception as e:
                    logger.debug(f"Error fetching HN item {item_id}: {e}")

        except Exception as e:
            logger.error(f"Error fetching Hacker News signals: {e}", exc_info=True)

        return signals
