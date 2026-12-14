import re
import xml.etree.ElementTree as ET
from typing import List, Optional
import requests

from config.settings import settings
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


BUYER_PAIN_KEYWORDS = {
    "buyer_intent": ["recommend", "looking for", "best ", "worth it", "buy", "alternative", "switch from", "roas", "cpa", "scaling"],
    "pain_point": ["struggling", "problem", "issue", "broken", "hate", "annoying", "expensive", "burned", "fatigue", "ban", "rejected"],
    "ad_creative": ["hook", "ugc", "creative", "video ad", "ctr", "cpm", "winner", "winning product", "lander"],
}


def _extract_intent_tags(text: str) -> List[str]:
    lowered = text.lower()
    tags: List[str] = []
    for tag, keywords in BUYER_PAIN_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            tags.append(tag)
    return tags or ["community_discussion"]


class RedditScraper(BaseScraper):
    """
    API-first Reddit scraper:
    1. Uses Reddit OAuth2 API (oauth.reddit.com) when REDDIT_CLIENT_ID & REDDIT_CLIENT_SECRET are configured.
    2. Falls back to public Reddit JSON (.json) and then RSS (.rss) if unconfigured or rate-limited (403/429).
    """
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 OpportunityRadar/1.0",
        "Accept": "application/json,text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }

    def __init__(self, subreddits: List[str], track: str = "Facebook Ads", limit_per_sub: int = 8):
        super().__init__(name=f"Reddit-{','.join(subreddits)}", track=track)
        self.subreddits = subreddits
        self.limit = limit_per_sub
        self._oauth_token: Optional[str] = None

    def _get_oauth_token(self) -> Optional[str]:
        if self._oauth_token:
            return self._oauth_token
        if not (settings.reddit_client_id and settings.reddit_client_secret):
            return None

        try:
            resp = requests.post(
                "https://www.reddit.com/api/v1/access_token",
                auth=(settings.reddit_client_id, settings.reddit_client_secret),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": settings.reddit_user_agent},
                timeout=8,
            )
            if resp.status_code == 200:
                self._oauth_token = resp.json().get("access_token")
                return self._oauth_token
            logger.warning(f"Reddit OAuth token request failed (HTTP {resp.status_code}). Falling back to public feeds.")
        except Exception as e:
            logger.warning(f"Reddit OAuth token request error: {e}")
        return None

    def _parse_json_children(self, sub: str, children: list) -> List[RawSignal]:
        signals: List[RawSignal] = []
        for item in children:
            post = item.get("data", {})
            if post.get("stickied", False):
                continue

            post_id = post.get("id", "")
            title = post.get("title", "").strip()
            selftext = post.get("selftext", "").strip()
            permalink = f"https://reddit.com{post.get('permalink', '')}"
            score = int(post.get("score", 0) or 0)
            num_comments = int(post.get("num_comments", 0) or 0)
            upvote_ratio = float(post.get("upvote_ratio", 0.0) or 0.0)

            body = selftext[:1200] if selftext else "(No body text - link post)"
            tags = _extract_intent_tags(f"{title} {body}")

            signals.append(
                RawSignal(
                    id=f"reddit_{sub}_{post_id}",
                    title=title,
                    body=body,
                    source=f"r/{sub}",
                    url=permalink,
                    track=self.track,
                    source_role="pain_discovery",
                    intent_tags=tags,
                    engagement_velocity={
                        "upvotes": score,
                        "num_comments": num_comments,
                        "upvote_ratio": upvote_ratio,
                        "engagement_score": score + (num_comments * 2),
                    },
                    metadata={
                        "upvotes": score,
                        "num_comments": num_comments,
                        "subreddit": sub,
                    },
                )
            )
        return signals

    def _fetch_rss_fallback(self, sub: str) -> List[RawSignal]:
        signals: List[RawSignal] = []
        rss_url = f"https://www.reddit.com/r/{sub}/hot/.rss?limit={self.limit}"
        try:
            resp = requests.get(rss_url, headers=self.DEFAULT_HEADERS, timeout=8)
            if resp.status_code != 200:
                return []
            root = ET.fromstring(resp.content)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall("atom:entry", ns)[: self.limit]:
                title_el = entry.find("atom:title", ns)
                link_el = entry.find("atom:link", ns)
                id_el = entry.find("atom:id", ns)
                content_el = entry.find("atom:content", ns)

                title = title_el.text.strip() if title_el is not None and title_el.text else ""
                link = link_el.attrib.get("href", "") if link_el is not None else ""
                raw_id = id_el.text.strip() if id_el is not None and id_el.text else link
                post_id = re.sub(r"[^a-zA-Z0-9_-]", "", raw_id.split("/")[-1]) or "rss"
                raw_content = content_el.text if content_el is not None and content_el.text else ""
                body = re.sub(r"<[^>]+>", " ", raw_content).strip()[:1200] or "(RSS entry)"

                signals.append(
                    RawSignal(
                        id=f"reddit_{sub}_{post_id}",
                        title=title,
                        body=body,
                        source=f"r/{sub} (RSS)",
                        url=link,
                        track=self.track,
                        source_role="pain_discovery",
                        intent_tags=_extract_intent_tags(f"{title} {body}"),
                        engagement_velocity={"api_backed": False},
                        metadata={"subreddit": sub, "fallback": "rss"},
                    )
                )
        except Exception as e:
            logger.warning(f"Reddit RSS fallback failed for r/{sub}: {e}")
        return signals

    def fetch_signals(self) -> List[RawSignal]:
        signals: List[RawSignal] = []
        token = self._get_oauth_token()

        for sub in self.subreddits:
            # 1. API-First: OAuth2
            if token:
                try:
                    oauth_url = f"https://oauth.reddit.com/r/{sub}/hot?limit={self.limit}"
                    headers = {"Authorization": f"bearer {token}", "User-Agent": settings.reddit_user_agent}
                    resp = requests.get(oauth_url, headers=headers, timeout=8)
                    if resp.status_code == 200:
                        children = resp.json().get("data", {}).get("children", [])
                        signals.extend(self._parse_json_children(sub, children))
                        continue
                    logger.warning(f"Reddit OAuth r/{sub} returned HTTP {resp.status_code}; falling back to public JSON.")
                except Exception as e:
                    logger.warning(f"Reddit OAuth r/{sub} error: {e}; falling back to public JSON.")

            # 2. Fallback: Public JSON
            public_url = f"https://www.reddit.com/r/{sub}/hot.json?limit={self.limit}"
            try:
                resp = requests.get(public_url, headers=self.DEFAULT_HEADERS, timeout=8)
                if resp.status_code == 200:
                    children = resp.json().get("data", {}).get("children", [])
                    signals.extend(self._parse_json_children(sub, children))
                elif resp.status_code in (403, 429):
                    logger.warning(
                        f"Reddit r/{sub} blocked unauthenticated JSON (HTTP {resp.status_code}). Trying RSS fallback..."
                    )
                    signals.extend(self._fetch_rss_fallback(sub))
                else:
                    logger.warning(f"Reddit r/{sub} returned unexpected status HTTP {resp.status_code}.")
            except Exception as e:
                logger.warning(f"Failed to fetch Reddit r/{sub}: {e}")

        return signals
