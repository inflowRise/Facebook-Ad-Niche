import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from src.models import RawSignal, Opportunity, RadarReport
from src.cache import SignalStateCache
from src.scrapers import (
    RedditScraper,
    GoogleTrendsScraper,
    MetaAdLibraryChecker,
    HackerNewsScraper,
    ProductHuntScraper,
    GitHubTrendingScraper
)
from src.scoring import OpportunityScoringEngine
from src.sheets import GoogleSheetsClient, MockSheetsLogger
from src.alerting import EmailNotifier, TelegramNotifier
from config.settings import settings

logger = logging.getLogger("OpportunityRadar.Pipeline")


class OpportunityRadar:
    def __init__(
        self,
        dry_run: bool = True,
        mock_mode: bool = False,
        tracks: Optional[List[str]] = None
    ):
        self.dry_run = dry_run
        self.mock_mode = mock_mode
        self.tracks = tracks or settings.tracks
        self.scoring_engine = OpportunityScoringEngine(force_mock=self.mock_mode)

    def collect_signals(self) -> List[RawSignal]:
        """Collects raw signals from configured sources or mock dataset."""
        if self.mock_mode:
            logger.info("Collecting signals from local mock dataset...")
            mock_file = settings.data_dir / "mock_signals.json"
            if mock_file.exists():
                with open(mock_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                signals = [RawSignal(**item) for item in data]
                logger.info(f"Loaded {len(signals)} signals from {mock_file.name}")
                return signals
            else:
                logger.warning(f"Mock file not found at {mock_file}. Falling back to live scrapers.")

        signals: List[RawSignal] = []

        # Track 1: Facebook Ads Focus
        if "facebook_ads" in self.tracks:
            logger.info("--- [Track: Facebook Ads] Running scrapers ---")
            reddit_fb = RedditScraper(
                subreddits=["FacebookAds", "ecommerce", "dropship", "PPC"],
                track="Facebook Ads",
                limit_per_sub=8
            )
            gtrends = GoogleTrendsScraper(geo="US", track="Facebook Ads", limit=10)
            meta_adlib = MetaAdLibraryChecker(track="Facebook Ads")

            signals.extend(reddit_fb.run())
            signals.extend(gtrends.run())
            signals.extend(meta_adlib.run())

        # Track 2: AI / Tech Advancements Focus
        if "ai_tech" in self.tracks:
            logger.info("--- [Track: AI/Tech] Running scrapers ---")
            hn = HackerNewsScraper(limit=10, track="AI/Tech")
            ph = ProductHuntScraper(limit=8, track="AI/Tech")
            gh = GitHubTrendingScraper(limit=8, track="AI/Tech")

            signals.extend(hn.run())
            signals.extend(ph.run())
            signals.extend(gh.run())

        if not self.mock_mode:
            cache = SignalStateCache()
            signals = cache.update_and_deduplicate(signals, persist=True)

        logger.info(f"Total raw signals gathered: {len(signals)}")
        return signals

    def score_opportunities(self, signals: List[RawSignal]) -> List[Opportunity]:
        """Synthesizes raw signals into high-potential scored opportunities."""
        if not signals:
            return []

        opportunities = self.scoring_engine.score_signals(signals)

        # Sort descending by Net Opportunity Score
        opportunities.sort(key=lambda o: o.net_opportunity_score, reverse=True)

        # Cap at maximum configured limit
        capped = opportunities[: settings.max_opportunities_per_run]
        logger.info(f"Top {len(capped)} opportunities retained after scoring.")
        return capped

    def log_to_sheets(self, opportunities: List[Opportunity]) -> int:
        """Appends rows to Google Sheet (or mock sheet in dry-run mode)."""
        if not opportunities:
            return 0

        # Check whether live credentials exist
        has_credentials = (
            bool(settings.google_service_account_json) or
            (settings.google_service_account_file and (settings.base_dir / settings.google_service_account_file).exists())
        )

        if self.dry_run or not has_credentials:
            if not has_credentials and not self.dry_run:
                logger.warning("No Google Service Account credentials found. Forcing mock sheet logging.")
            logger.info("Executing Google Sheets logging in DRY-RUN / MOCK mode...")
            mock_logger = MockSheetsLogger()
            return mock_logger.append_opportunities(opportunities)
        else:
            logger.info(f"Connecting to live Google Sheet [{settings.google_sheet_id}]...")
            sheets_client = GoogleSheetsClient(
                sheet_id=settings.google_sheet_id,
                worksheet_name=settings.google_sheet_worksheet,
                service_account_file=settings.google_service_account_file,
                service_account_json=settings.google_service_account_json,
                track_worksheets={
                    "Facebook Ads": settings.google_sheet_facebook_worksheet,
                    "facebook_ads": settings.google_sheet_facebook_worksheet,
                    "AI/Tech": settings.google_sheet_tech_worksheet,
                    "ai_tech": settings.google_sheet_tech_worksheet,
                },
            )
            return sheets_client.append_opportunities(opportunities)

    def dispatch_alerts(self, opportunities: List[Opportunity], force_send: bool = False) -> bool:
        """Dispatches email digest alert (and updates opp.alert_sent flag)."""
        if not opportunities:
            return False

        # Filter opportunities above alert threshold
        qualified = [
            opp for opp in opportunities
            if opp.net_opportunity_score >= settings.min_net_score_alert
        ]

        if not qualified:
            logger.info(f"No opportunities met the minimum alert threshold (>= {settings.min_net_score_alert}).")
            return False

        email_notifier = EmailNotifier(dry_run=self.dry_run and not force_send)
        success = email_notifier.send_digest(qualified)

        if success and not self.dry_run:
            for opp in qualified:
                opp.alert_sent = "Yes"

        # Optional Telegram alert stub trigger
        if settings.telegram_bot_token and settings.telegram_chat_id:
            TelegramNotifier().send_digest(qualified)

        return success

    def run(self, force_send_alert: bool = False) -> RadarReport:
        """Full end-to-end execution of Opportunity Radar."""
        run_date = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        logger.info(f"============================================================")
        logger.info(f"  STARTING OPPORTUNITY RADAR RUN - {run_date}")
        logger.info(f"  Mode: {'DRY-RUN' if self.dry_run else 'LIVE'} | Mock: {self.mock_mode}")
        logger.info(f"  Tracks: {', '.join(self.tracks)}")
        logger.info(f"============================================================")

        # 1. Scrape Signals
        signals = self.collect_signals()

        # 2. Score with AI Fallback Engine
        opportunities = self.score_opportunities(signals)

        # 3. Dispatch Email Alert Digest (so Alert Sent column accurately reflects status)
        alerts_sent = self.dispatch_alerts(opportunities, force_send=force_send_alert)

        # 4. Log to Google Sheet (11 Columns per track sheet)
        rows_logged = self.log_to_sheets(opportunities)

        report = RadarReport(
            run_date=run_date,
            signals_scanned=len(signals),
            opportunities_found=len(opportunities),
            opportunities=opportunities,
            alerts_dispatched=1 if alerts_sent else 0
        )

        logger.info(f"============================================================")
        logger.info(f"  RADAR RUN COMPLETED")
        logger.info(f"  Signals Scanned:       {report.signals_scanned}")
        logger.info(f"  Opportunities Scored:  {report.opportunities_found}")
        logger.info(f"  Rows Logged to Sheet:  {rows_logged}")
        logger.info(f"  Alert Digest Status:   {'Dispatched/Previewed' if alerts_sent else 'Skipped'}")
        logger.info(f"============================================================")

        return report
