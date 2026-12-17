from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from typing import Any, Dict, List, Optional, Sequence

import requests

from config.constants import (
    DEFAULT_COUNTRY_CODE,
    DEFAULT_YOUTUBE_LOOKBACK_DAYS,
    DEFAULT_YOUTUBE_RESULTS_PER_KEYWORD,
    DEFAULT_YOUTUBE_SIGNAL_LIMIT,
    SOURCE_ROLE_DEMAND_SIGNAL,
    TRACK_LABEL_FACEBOOK_ADS,
)
from src.models import RawSignal
from src.scrapers.base import BaseScraper, logger


class YouTubeTrendScraper(BaseScraper):
    """Fast-growing recent videos for seed product keywords.

    Uses the official YouTube Data API with the owner's own free key.
    Quota (default 10,000 units/day): each keyword costs one search call
    (100 units) plus one batched statistics call per 50 videos (1 unit), so
    the default 10 keywords use roughly 1,010 units per run. Without a key
    the scraper is dormant and returns nothing.
    """

    SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
    VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
    WATCH_URL_TEMPLATE = "https://www.youtube.com/watch?v={video_id}"
    SOURCE_NAME = "YouTube Data API"
    INTENT_TAGS = ["video_demand", "creative_reference"]
    REQUEST_TIMEOUT_SECONDS = 10
    VIDEO_STATS_BATCH_SIZE = 50
    PUBLISHED_AFTER_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
    MIN_VIDEO_AGE_DAYS = 1.0
    SECONDS_PER_DAY = 86400
    QUOTA_ERROR_REASONS = ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded")

    def __init__(
        self,
        api_key: Optional[str],
        seed_keywords: Sequence[str],
        limit: int = DEFAULT_YOUTUBE_SIGNAL_LIMIT,
        results_per_keyword: int = DEFAULT_YOUTUBE_RESULTS_PER_KEYWORD,
        lookback_days: int = DEFAULT_YOUTUBE_LOOKBACK_DAYS,
        region_code: str = DEFAULT_COUNTRY_CODE,
        track: str = TRACK_LABEL_FACEBOOK_ADS,
        now: Optional[datetime] = None,
    ):
        super().__init__(name="YouTubeTrends", track=track)
        self.api_key = api_key
        self.seed_keywords = list(seed_keywords)
        self.limit = limit
        self.results_per_keyword = results_per_keyword
        self.lookback_days = lookback_days
        self.region_code = region_code
        self._now = now

    def _current_time(self) -> datetime:
        return self._now or datetime.now(timezone.utc)

    def _get(self, url: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """GET helper that never logs the request URL (it carries the key)."""
        try:
            resp = requests.get(
                url,
                params={**params, "key": self.api_key},
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            logger.warning(f"YouTube request failed ({type(exc).__name__}).")
            return None
        if resp.status_code != HTTPStatus.OK:
            reason = self._error_reason(resp)
            logger.warning(
                f"YouTube API returned HTTP {resp.status_code} ({reason})."
            )
            if reason in self.QUOTA_ERROR_REASONS:
                raise _QuotaExhausted()
            return None
        return resp.json()

    @staticmethod
    def _error_reason(resp: Any) -> str:
        try:
            errors = resp.json().get("error", {}).get("errors", [])
            return errors[0].get("reason", "unknown") if errors else "unknown"
        except ValueError:
            return "unknown"

    def _search_keyword(self, keyword: str, published_after: str) -> List[Dict[str, Any]]:
        data = self._get(
            self.SEARCH_URL,
            {
                "part": "snippet",
                "type": "video",
                "order": "viewCount",
                "q": keyword,
                "maxResults": self.results_per_keyword,
                "publishedAfter": published_after,
                "regionCode": self.region_code,
            },
        )
        return (data or {}).get("items", [])

    def _fetch_statistics(self, video_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        stats: Dict[str, Dict[str, Any]] = {}
        for index in range(0, len(video_ids), self.VIDEO_STATS_BATCH_SIZE):
            batch = video_ids[index: index + self.VIDEO_STATS_BATCH_SIZE]
            data = self._get(
                self.VIDEOS_URL, {"part": "statistics", "id": ",".join(batch)}
            )
            for item in (data or {}).get("items", []):
                stats[item.get("id", "")] = item.get("statistics", {})
        return stats

    def fetch_signals(self) -> List[RawSignal]:
        if not self.api_key:
            logger.info("YOUTUBE_API_KEY not set; YouTube source is dormant.")
            return []

        now = self._current_time()
        published_after = (
            now - timedelta(days=self.lookback_days)
        ).strftime(self.PUBLISHED_AFTER_FORMAT)

        found: Dict[str, Dict[str, Any]] = {}
        try:
            for keyword in self.seed_keywords:
                for item in self._search_keyword(keyword, published_after):
                    video_id = (item.get("id") or {}).get("videoId")
                    if video_id and video_id not in found:
                        found[video_id] = {
                            "keyword": keyword,
                            "snippet": item.get("snippet", {}),
                        }
            statistics = self._fetch_statistics(list(found)) if found else {}
        except _QuotaExhausted:
            logger.warning("YouTube quota exhausted; stopping this source for the run.")
            statistics = {}
            found = {}

        signals: List[RawSignal] = []
        for video_id, info in found.items():
            stats = statistics.get(video_id)
            snippet = info["snippet"]
            if not stats:
                continue
            published = self._parse_published(snippet.get("publishedAt"))
            if published is None:
                continue
            views = int(stats.get("viewCount", 0))
            age_days = max(
                (now - published).total_seconds() / self.SECONDS_PER_DAY,
                self.MIN_VIDEO_AGE_DAYS,
            )
            views_per_day = views / age_days
            title = (snippet.get("title") or "").strip()
            keyword = info["keyword"]
            signals.append(
                RawSignal(
                    id=f"youtube_{video_id}",
                    title=f"YouTube momentum for '{keyword}': {title}",
                    body=(
                        f"Video published {age_days:.0f} days ago has {views} views "
                        f"(~{views_per_day:.0f}/day) for the search '{keyword}'. "
                        f"Channel: {snippet.get('channelTitle', 'unknown')}."
                    ),
                    source=self.SOURCE_NAME,
                    url=self.WATCH_URL_TEMPLATE.format(video_id=video_id),
                    track=self.track,
                    source_role=SOURCE_ROLE_DEMAND_SIGNAL,
                    intent_tags=list(self.INTENT_TAGS),
                    engagement_velocity={
                        "views": views,
                        "views_per_day": round(views_per_day),
                        "likes": int(stats.get("likeCount", 0)),
                        "comments": int(stats.get("commentCount", 0)),
                        "age_days": round(age_days),
                        "api_backed": True,
                    },
                    metadata={"keyword": keyword, "video_id": video_id},
                )
            )

        signals.sort(
            key=lambda s: s.engagement_velocity["views_per_day"], reverse=True
        )
        return signals[: self.limit]

    def _parse_published(self, value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.strptime(value, self.PUBLISHED_AFTER_FORMAT).replace(
                tzinfo=timezone.utc
            )
        except ValueError:
            return None


class _QuotaExhausted(Exception):
    """Raised internally to stop spending quota once the daily limit is hit."""
