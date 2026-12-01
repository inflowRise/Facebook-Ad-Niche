import requests
from typing import List
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class RedditScraper(BaseScraper):
    """
    Scrapes Reddit community discussions via public endpoints.
    Falls back gracefully if Reddit blocks public IP requests (HTTP 403/429).
    """
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 OpportunityRadar/1.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    def __init__(self, subreddits: List[str], track: str = "Facebook Ads", limit_per_sub: int = 8):
        super().__init__(name=f"Reddit-{','.join(subreddits)}", track=track)
        self.subreddits = subreddits
        self.limit = limit_per_sub

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []

        for sub in self.subreddits:
            url = f"https://www.reddit.com/r/{sub}/hot.json?limit={self.limit}"
            try:
                resp = requests.get(url, headers=self.DEFAULT_HEADERS, timeout=8)
                if resp.status_code == 200:
                    data = resp.json()
                    children = data.get("data", {}).get("children", [])

                    for item in children:
                        post = item.get("data", {})
                        if post.get("stickied", False):
                            continue

                        post_id = post.get("id", "")
                        title = post.get("title", "").strip()
                        selftext = post.get("selftext", "").strip()
                        permalink = f"https://reddit.com{post.get('permalink', '')}"
                        score = post.get("score", 0)
                        num_comments = post.get("num_comments", 0)

                        body = selftext[:1200] if selftext else "(No body text - link post)"

                        signals.append(
                            RawSignal(
                                id=f"reddit_{sub}_{post_id}",
                                title=title,
                                body=body,
                                source=f"r/{sub}",
                                url=permalink,
                                track=self.track,
                                metadata={
                                    "upvotes": score,
                                    "num_comments": num_comments,
                                    "subreddit": sub
                                }
                            )
                        )
                elif resp.status_code in (403, 429):
                    logger.warning(
                        f"Reddit r/{sub} blocked unauthenticated IP (HTTP {resp.status_code}). "
                        f"Skipping r/{sub} gracefully without failing the radar."
                    )
                else:
                    logger.warning(f"Reddit r/{sub} returned unexpected status HTTP {resp.status_code}.")

            except Exception as e:
                logger.warning(f"Failed to fetch Reddit r/{sub}: {e}")

        return signals
