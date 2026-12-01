import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from typing import List
from src.scrapers.base import BaseScraper, logger
from src.models import RawSignal


class GitHubTrendingScraper(BaseScraper):
    TRENDING_URL = "https://github.com/trending?since=daily"
    SEARCH_API_URL = "https://api.github.com/search/repositories"
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 OpportunityRadar/1.0"
    }

    def __init__(self, limit: int = 10, track: str = "AI/Tech"):
        super().__init__(name="GitHubTrending", track=track)
        self.limit = limit

    def fetch_signals(self) -> List[RawSignal]:
        signals = self._scrape_trending_page()
        if not signals:
            signals = self._fetch_from_search_api()
        return signals[:self.limit]

    def _scrape_trending_page(self) -> List[RawSignal]:
        signals: List[RawSignal] = []
        try:
            resp = requests.get(self.TRENDING_URL, headers=self.DEFAULT_HEADERS, timeout=8)
            if resp.status_code != 200:
                logger.warning(f"GitHub Trending returned HTTP {resp.status_code}")
                return []

            soup = BeautifulSoup(resp.text, "html.parser")
            rows = soup.find_all("article", class_="Box-row")

            for row in rows:
                h2 = row.find("h2")
                if not h2:
                    continue
                a = h2.find("a")
                if not a:
                    continue
                repo_path = a.get("href", "").strip().strip("/")
                repo_url = f"https://github.com/{repo_path}"
                repo_name = repo_path.split("/")[-1] if "/" in repo_path else repo_path

                p = row.find("p")
                desc = p.text.strip() if p else "No description provided."

                # Stars today
                stars_today = ""
                span_stars = row.find("span", class_="d-inline-block float-sm-right")
                if span_stars:
                    stars_today = span_stars.text.strip()

                body = f"GitHub Trending Repo: {repo_path}. {desc} ({stars_today})".strip()
                signals.append(
                    RawSignal(
                        id=f"gh_{repo_path.replace('/', '_')}",
                        title=f"Trending GitHub: {repo_name}",
                        body=body,
                        source="GitHub Trending",
                        url=repo_url,
                        track=self.track,
                        metadata={
                            "repo_path": repo_path,
                            "stars_today": stars_today
                        }
                    )
                )
        except Exception as e:
            logger.warning(f"GitHub Trending scraping failed: {e}")

        return signals

    def _fetch_from_search_api(self) -> List[RawSignal]:
        signals: List[RawSignal] = []
        try:
            # Query repos created in last 7 days sorted by stars
            date_since = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
            url = f"{self.SEARCH_API_URL}?q=created:>{date_since}+stars:>50&sort=stars&order=desc&per_page={self.limit}"
            resp = requests.get(url, headers=self.DEFAULT_HEADERS, timeout=8)
            if resp.status_code != 200:
                return []
            items = resp.json().get("items", [])
            for item in items:
                name = item.get("name", "")
                full_name = item.get("full_name", "")
                html_url = item.get("html_url", "")
                desc = item.get("description") or "No description"
                stars = item.get("stargazers_count", 0)

                signals.append(
                    RawSignal(
                        id=f"gh_api_{name}",
                        title=f"Trending GitHub: {name}",
                        body=f"{desc} (Stars: {stars})",
                        source="GitHub API Search",
                        url=html_url,
                        track=self.track,
                        metadata={"stars": stars, "full_name": full_name}
                    )
                )
        except Exception as e:
            logger.warning(f"GitHub API fallback failed: {e}")
        return signals
