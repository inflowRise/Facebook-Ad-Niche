import re
import xml.etree.ElementTree as ET
from typing import List, Optional
import requests
from http import HTTPStatus

from config.constants import (
    BROWSER_USER_AGENT,
    SOURCE_ROLE_PAIN_DISCOVERY,
    TRACK_LABEL_FACEBOOK_ADS,
)
from config.settings import settings
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


DEFAULT_INTENT_TAG = "community_discussion"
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
    return tags or [DEFAULT_INTENT_TAG]


class RedditScraper(BaseScraper):
    """
    API-first Reddit scraper:
    1. Uses Reddit OAuth2 API (oauth.reddit.com) when REDDIT_CLIENT_ID & REDDIT_CLIENT_SECRET are configured.
    2. Falls back to public Reddit JSON (.json) and then RSS (.rss) if unconfigured or rate-limited (403/429).
    """
    OAUTH_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
    OAUTH_HOT_URL_TEMPLATE = "https://oauth.reddit.com/r/{subreddit}/hot?limit={limit}"
    PUBLIC_HOT_JSON_URL_TEMPLATE = (
        "https://www.reddit.com/r/{subreddit}/hot.json?limit={limit}"
    )
    PUBLIC_HOT_RSS_URL_TEMPLATE = (
        "https://www.reddit.com/r/{subreddit}/hot/.rss?limit={limit}"
    )
    PERMALINK_URL_TEMPLATE = "https://reddit.com{permalink}"
    ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
    DEFAULT_LIMIT_PER_SUBREDDIT = 8
    REQUEST_TIMEOUT_SECONDS = 8
    MAX_BODY_CHARS = 1200
    COMMENT_ENGAGEMENT_WEIGHT = 2
    ACCEPT_HEADER = (
        "application/json,text/html,application/xhtml+xml,"
        "application/xml;q=0.9,*/*;q=0.8"
    )
    ACCEPT_LANGUAGE_HEADER = "en-US,en;q=0.5"
    FALLBACK_HTTP_STATUSES = (
        HTTPStatus.FORBIDDEN,
        HTTPStatus.TOO_MANY_REQUESTS,
    )
    DEFAULT_HEADERS = {
        "User-Agent": BROWSER_USER_AGENT,
        "Accept": ACCEPT_HEADER,
        "Accept-Language": ACCEPT_LANGUAGE_HEADER,
    }

    def __init__(
        self,
        subreddits: List[str],
        track: str = TRACK_LABEL_FACEBOOK_ADS,
        limit_per_sub: int = DEFAULT_LIMIT_PER_SUBREDDIT,
    ):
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
                self.OAUTH_TOKEN_URL,
                auth=(settings.reddit_client_id, settings.reddit_client_secret),
                data={"grant_type": "client_credentials"},
                headers={"User-Agent": settings.reddit_user_agent},
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
            if resp.status_code == HTTPStatus.OK:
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
            permalink = self.PERMALINK_URL_TEMPLATE.format(
                permalink=post.get("permalink", "")
            )
            score = int(post.get("score", 0) or 0)
            num_comments = int(post.get("num_comments", 0) or 0)
            upvote_ratio = float(post.get("upvote_ratio", 0.0) or 0.0)

            body = selftext[: self.MAX_BODY_CHARS] if selftext else "(No body text - link post)"
            tags = _extract_intent_tags(f"{title} {body}")

            signals.append(
                RawSignal(
                    id=f"reddit_{sub}_{post_id}",
                    title=title,
                    body=body,
                    source=f"r/{sub}",
                    url=permalink,
                    track=self.track,
                    source_role=SOURCE_ROLE_PAIN_DISCOVERY,
                    intent_tags=tags,
                    engagement_velocity={
                        "upvotes": score,
                        "num_comments": num_comments,
                        "upvote_ratio": upvote_ratio,
                        "engagement_score": score + (num_comments * self.COMMENT_ENGAGEMENT_WEIGHT),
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
        rss_url = self.PUBLIC_HOT_RSS_URL_TEMPLATE.format(
            subreddit=sub, limit=self.limit
        )
        try:
            resp = requests.get(rss_url, headers=self.DEFAULT_HEADERS, timeout=self.REQUEST_TIMEOUT_SECONDS)
            if resp.status_code != HTTPStatus.OK:
                return []
            root = ET.fromstring(resp.content)
            ns = {"atom": self.ATOM_NAMESPACE}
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
                body = re.sub(r"<[^>]+>", " ", raw_content).strip()[: self.MAX_BODY_CHARS] or "(RSS entry)"

                signals.append(
                    RawSignal(
                        id=f"reddit_{sub}_{post_id}",
                        title=title,
                        body=body,
                        source=f"r/{sub} (RSS)",
                        url=link,
                        track=self.track,
                        source_role=SOURCE_ROLE_PAIN_DISCOVERY,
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
                    oauth_url = self.OAUTH_HOT_URL_TEMPLATE.format(
                        subreddit=sub, limit=self.limit
                    )
                    headers = {"Authorization": f"bearer {token}", "User-Agent": settings.reddit_user_agent}
                    resp = requests.get(oauth_url, headers=headers, timeout=self.REQUEST_TIMEOUT_SECONDS)
                    if resp.status_code == HTTPStatus.OK:
                        children = resp.json().get("data", {}).get("children", [])
                        signals.extend(self._parse_json_children(sub, children))
                        continue
                    logger.warning(f"Reddit OAuth r/{sub} returned HTTP {resp.status_code}; falling back to public JSON.")
                except Exception as e:
                    logger.warning(f"Reddit OAuth r/{sub} error: {e}; falling back to public JSON.")

            # 2. Fallback: Public JSON
            public_url = self.PUBLIC_HOT_JSON_URL_TEMPLATE.format(
                    subreddit=sub, limit=self.limit
                )
            try:
                resp = requests.get(public_url, headers=self.DEFAULT_HEADERS, timeout=self.REQUEST_TIMEOUT_SECONDS)
                if resp.status_code == HTTPStatus.OK:
                    children = resp.json().get("data", {}).get("children", [])
                    signals.extend(self._parse_json_children(sub, children))
                elif resp.status_code in self.FALLBACK_HTTP_STATUSES:
                    logger.warning(
                        f"Reddit r/{sub} blocked unauthenticated JSON (HTTP {resp.status_code}). Trying RSS fallback..."
                    )
                    signals.extend(self._fetch_rss_fallback(sub))
                else:
                    logger.warning(f"Reddit r/{sub} returned unexpected status HTTP {resp.status_code}.")
            except Exception as e:
                logger.warning(f"Failed to fetch Reddit r/{sub}: {e}")

        return signals
