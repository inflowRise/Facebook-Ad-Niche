from datetime import date, datetime, timedelta, timezone
from http import HTTPStatus
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

import requests

from config.constants import (
    APP_USER_AGENT,
    DEFAULT_WIKIPEDIA_PROJECT,
    DEFAULT_WIKIPEDIA_SIGNAL_LIMIT,
    SOURCE_ROLE_DEMAND_SIGNAL,
    TRACK_LABEL_FACEBOOK_ADS,
)
from src.models import RawSignal
from src.scrapers.base import BaseScraper, logger


class WikipediaPageviewsScraper(BaseScraper):
    """Momentum of public interest in seed niche articles.

    Uses the keyless Wikimedia pageviews REST API. A signal is emitted only
    when an article's recent daily average clearly exceeds its own baseline,
    so steady high-traffic articles do not flood the pipeline.
    """

    API_URL_TEMPLATE = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        "{project}/all-access/user/{article}/daily/{start}/{end}"
    )
    ARTICLE_URL_TEMPLATE = "https://{project}.org/wiki/{article}"
    PAGEVIEWS_TOOL_URL_TEMPLATE = (
        "https://pageviews.wmcloud.org/?pages={article}"
        "&project={project}.org&platform=all-access&agent=user"
    )
    SOURCE_NAME = "Wikipedia Pageviews"
    INTENT_TAGS = ["rising_interest", "informational_demand"]
    REQUEST_TIMEOUT_SECONDS = 10
    # The API publishes complete days only, so the window ends yesterday.
    DATA_LAG_DAYS = 1
    RECENT_WINDOW_DAYS = 7
    BASELINE_WINDOW_DAYS = 28
    MIN_RECENT_DAILY_VIEWS = 50
    MIN_GROWTH_RATIO = 1.25
    TIMESTAMP_DATE_CHARS = 8
    API_DATE_FORMAT = "%Y%m%d"
    GROWTH_DECIMAL_PLACES = 2

    def __init__(
        self,
        seed_articles: Sequence[str],
        project: str = DEFAULT_WIKIPEDIA_PROJECT,
        limit: int = DEFAULT_WIKIPEDIA_SIGNAL_LIMIT,
        track: str = TRACK_LABEL_FACEBOOK_ADS,
        today: Optional[date] = None,
    ):
        super().__init__(name="WikipediaPageviews", track=track)
        self.seed_articles = list(seed_articles)
        self.project = project
        self.limit = limit
        self._today = today

    def _window(self) -> Tuple[date, date]:
        today = self._today or datetime.now(timezone.utc).date()
        end = today - timedelta(days=self.DATA_LAG_DAYS)
        total_days = self.RECENT_WINDOW_DAYS + self.BASELINE_WINDOW_DAYS
        start = end - timedelta(days=total_days - 1)
        return start, end

    def _fetch_daily_views(
        self, article: str, start: date, end: date
    ) -> Optional[Dict[date, int]]:
        url = self.API_URL_TEMPLATE.format(
            project=self.project,
            article=quote(article, safe=""),
            start=start.strftime(self.API_DATE_FORMAT),
            end=end.strftime(self.API_DATE_FORMAT),
        )
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": APP_USER_AGENT},
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            logger.warning(f"Wikipedia pageviews request failed for {article}: {exc}")
            return None
        if resp.status_code == HTTPStatus.NOT_FOUND:
            logger.debug(f"No Wikipedia pageview data for article {article}.")
            return None
        if resp.status_code != HTTPStatus.OK:
            logger.warning(
                f"Wikipedia pageviews returned HTTP {resp.status_code} for {article}."
            )
            return None

        views: Dict[date, int] = {}
        for item in resp.json().get("items", []):
            stamp = str(item.get("timestamp", ""))[: self.TIMESTAMP_DATE_CHARS]
            try:
                day = datetime.strptime(stamp, self.API_DATE_FORMAT).date()
            except ValueError:
                continue
            views[day] = int(item.get("views", 0))
        return views

    def _build_signal(
        self, article: str, views: Dict[date, int], start: date, end: date
    ) -> Optional[Tuple[float, RawSignal]]:
        # The API omits days with zero views, so missing days count as 0.
        total_days = self.RECENT_WINDOW_DAYS + self.BASELINE_WINDOW_DAYS
        series = [
            views.get(start + timedelta(days=offset), 0)
            for offset in range(total_days)
        ]
        baseline = series[: self.BASELINE_WINDOW_DAYS]
        recent = series[self.BASELINE_WINDOW_DAYS:]
        baseline_avg = sum(baseline) / len(baseline)
        recent_avg = sum(recent) / len(recent)
        if baseline_avg <= 0 or recent_avg < self.MIN_RECENT_DAILY_VIEWS:
            return None
        growth = recent_avg / baseline_avg
        if growth < self.MIN_GROWTH_RATIO:
            return None

        readable = article.replace("_", " ")
        growth_rounded = round(growth, self.GROWTH_DECIMAL_PLACES)
        body = (
            f"Wikipedia ({self.project}) pageviews for '{readable}': last "
            f"{self.RECENT_WINDOW_DAYS} days average {recent_avg:.0f} views/day "
            f"vs {baseline_avg:.0f} views/day over the prior "
            f"{self.BASELINE_WINDOW_DAYS} days (x{growth_rounded})."
        )
        signal = RawSignal(
            id=f"wikipedia_{self.project}_{article.lower()}",
            title=f"Rising public interest: {readable}",
            body=body,
            source=self.SOURCE_NAME,
            url=self.PAGEVIEWS_TOOL_URL_TEMPLATE.format(
                article=quote(article, safe=""), project=self.project
            ),
            track=self.track,
            source_role=SOURCE_ROLE_DEMAND_SIGNAL,
            intent_tags=list(self.INTENT_TAGS),
            engagement_velocity={
                "recent_daily_avg": round(recent_avg),
                "baseline_daily_avg": round(baseline_avg),
                "growth_ratio": growth_rounded,
                "recent_window_days": self.RECENT_WINDOW_DAYS,
                "baseline_window_days": self.BASELINE_WINDOW_DAYS,
                "api_backed": True,
            },
            metadata={
                "article": article,
                "project": self.project,
                "window_end": end.isoformat(),
            },
        )
        return growth, signal

    def fetch_signals(self) -> List[RawSignal]:
        start, end = self._window()
        candidates: List[Tuple[float, RawSignal]] = []
        for article in self.seed_articles:
            views = self._fetch_daily_views(article, start, end)
            if views is None:
                continue
            built = self._build_signal(article, views, start, end)
            if built:
                candidates.append(built)
        candidates.sort(key=lambda pair: pair[0], reverse=True)
        return [signal for _, signal in candidates[: self.limit]]
