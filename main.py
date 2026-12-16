import argparse
import sys
import logging
from config.constants import ALL_TRACKS, TRACK_CHOICE_ALL
from config.settings import settings
from src.radar import OpportunityRadar

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
CLI_LOGGER_NAME = "OpportunityRadar.CLI"
logger = logging.getLogger(CLI_LOGGER_NAME)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Facebook Ads Niche & AI/Tech Opportunity Radar - Zero-Cost Portable Intelligence"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=None,
        help="Run without modifying live Google Sheet or sending live emails (generates local CSV/HTML previews)."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run in live production mode (appends to Google Sheet and sends SMTP email digest)."
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use offline mock signals and deterministic rule-based scorer (zero network & zero API usage)."
    )
    parser.add_argument(
        "--track",
        type=str,
        choices=[TRACK_CHOICE_ALL, *ALL_TRACKS],
        default=None,
        help="Specific track to scan. Defaults to configured RADAR_TRACKS."
    )
    parser.add_argument(
        "--send-alert",
        action="store_true",
        help="Force send real email alert even if in dry-run mode (requires valid SMTP config)."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Override max opportunities to score and record."
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Determine dry-run vs live
    if args.live:
        dry_run = False
    elif args.dry_run is not None:
        dry_run = args.dry_run
    else:
        dry_run = settings.dry_run

    mock_mode = args.mock or settings.mock_mode

    # Tracks configuration
    if args.track == TRACK_CHOICE_ALL:
        tracks = list(ALL_TRACKS)
    elif args.track:
        tracks = [args.track]
    else:
        tracks = settings.tracks

    if args.limit:
        settings.max_opportunities_per_run = args.limit

    radar = OpportunityRadar(
        dry_run=dry_run,
        mock_mode=mock_mode,
        tracks=tracks
    )

    report = radar.run(force_send_alert=args.send_alert)
    return 0 if report.opportunities_found > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
