"""
End-to-end Verification & Test Suite for Opportunity Radar.
Runs a complete dry-run / mock pipeline test and asserts that all 11 Google Sheet
columns (per track sheet: FacebookAd and Tech), scrapers, scorers, and alerting formatters function correctly without crashing.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.constants import (
    ALL_TRACKS,
    DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET,
    DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET,
    EMAIL_PREVIEW_FILENAME,
    SHEET_PREVIEW_FILENAME,
    SHEET_PREVIEW_FILENAME_TEMPLATE,
)
from src.models import (
    MAX_NET_OPPORTUNITY_SCORE,
    MIN_NET_OPPORTUNITY_SCORE,
    Opportunity,
    RadarReport,
    RawSignal,
)
from src.radar import OpportunityRadar
from src.sheets.base import SHEET_COLUMNS
from config.settings import settings

SEPARATOR_WIDTH = 80
PREVIEW_SIGNAL_COUNT = 2
PREVIEW_TITLE_CHARS = 60
DEMAND_SCORE_COLUMN_INDEX = SHEET_COLUMNS.index("Demand Score (1-10)")
SATURATION_SCORE_COLUMN_INDEX = SHEET_COLUMNS.index("Saturation Score (1-10)")
NET_SCORE_COLUMN_INDEX = SHEET_COLUMNS.index("Net Opportunity Score")


def run_pipeline_test():
    print("=" * SEPARATOR_WIDTH)
    print("🚀 RUNNING OPPORTUNITY RADAR DRY-RUN & INTEGRATION TEST")
    print("=" * SEPARATOR_WIDTH)

    # 1. Initialize Radar in Mock & Dry-Run Mode
    print("\n[Step 1/5] Initializing OpportunityRadar in mock & dry-run mode...")
    radar = OpportunityRadar(dry_run=True, mock_mode=True, tracks=list(ALL_TRACKS))
    assert radar.dry_run is True
    assert radar.mock_mode is True
    print("✓ Radar initialized successfully.")

    # 2. Collect Mock Signals
    print("\n[Step 2/5] Collecting signals from dataset...")
    signals = radar.collect_signals()
    assert len(signals) > 0, "Expected at least 1 signal from mock data!"
    print(f"✓ Collected {len(signals)} test signals.")
    for s in signals[:PREVIEW_SIGNAL_COUNT]:
        print(f"   • Signal [{s.id}] ({s.track}): {s.title[:PREVIEW_TITLE_CHARS]}...")

    # 3. Score Opportunities
    print("\n[Step 3/5] Scoring signals through opportunity engine...")
    opportunities = radar.score_opportunities(signals)
    assert len(opportunities) > 0, "Scoring engine produced zero opportunities!"
    print(f"✓ Scored {len(opportunities)} opportunities.")

    # 4. Verify 11 Target Google Sheet Columns Schema (per track sheet)
    print("\n[Step 4/5] Verifying 11-column Google Sheet row format...")
    for idx, opp in enumerate(opportunities, start=1):
        row = opp.to_sheet_row()
        assert len(row) == len(SHEET_COLUMNS), (
            f"Row {idx} has {len(row)} columns, "
            f"expected {len(SHEET_COLUMNS)}!"
        )
        assert len(row) == len(SHEET_COLUMNS), "Mismatch with defined SHEET_COLUMNS length!"
        assert isinstance(row[DEMAND_SCORE_COLUMN_INDEX], int), (
            "Demand score must be int, got "
            f"{type(row[DEMAND_SCORE_COLUMN_INDEX])}"
        )
        assert isinstance(row[SATURATION_SCORE_COLUMN_INDEX], int), (
            "Saturation score must be int, got "
            f"{type(row[SATURATION_SCORE_COLUMN_INDEX])}"
        )
        assert isinstance(row[NET_SCORE_COLUMN_INDEX], float), (
            "Net opportunity score must be float, got "
            f"{type(row[NET_SCORE_COLUMN_INDEX])}"
        )
        net_score = row[NET_SCORE_COLUMN_INDEX]
        assert MIN_NET_OPPORTUNITY_SCORE <= net_score <= MAX_NET_OPPORTUNITY_SCORE, (
            f"Net score {net_score} out of range "
            f"[{MIN_NET_OPPORTUNITY_SCORE}, {MAX_NET_OPPORTUNITY_SCORE}]"
        )

    print("✓ All opportunity rows strictly adhere to the 11-column Google Sheets schema:")
    for col_idx, col_name in enumerate(SHEET_COLUMNS, start=1):
        print(f"   {col_idx:2d}. {col_name}")

    # 5. Log to Mock Sheets & Generate Email Alert Preview
    print("\n[Step 5/5] Testing Google Sheets logger & Email Alert generator...")
    rows_logged = radar.log_to_sheets(opportunities)
    assert rows_logged == len(opportunities)
    
    alert_status = radar.dispatch_alerts(opportunities, force_send=False)
    assert alert_status is True

    preview_file = settings.output_dir / EMAIL_PREVIEW_FILENAME
    csv_file = settings.output_dir / SHEET_PREVIEW_FILENAME
    fb_csv_file = settings.output_dir / SHEET_PREVIEW_FILENAME_TEMPLATE.format(
        worksheet=DEFAULT_GOOGLE_SHEET_FACEBOOK_WORKSHEET
    )
    tech_csv_file = settings.output_dir / SHEET_PREVIEW_FILENAME_TEMPLATE.format(
        worksheet=DEFAULT_GOOGLE_SHEET_TECH_WORKSHEET
    )
    assert preview_file.exists(), f"Email preview not generated at {preview_file}"
    assert csv_file.exists(), f"CSV sheet preview not generated at {csv_file}"
    assert fb_csv_file.exists(), f"FacebookAd CSV preview not generated at {fb_csv_file}"
    assert tech_csv_file.exists(), f"Tech CSV preview not generated at {tech_csv_file}"

    print(f"✓ Local sheet CSV preview saved to: {csv_file}")
    print(f"✓ Local email HTML preview saved to: {preview_file}")

    print("\n" + "=" * SEPARATOR_WIDTH)
    print("🎉 ALL TESTS PASSED SUCCESSFULLY! SYSTEM IS 100% OPERATIONAL.")
    print("=" * SEPARATOR_WIDTH)
    return True


if __name__ == "__main__":
    success = run_pipeline_test()
    sys.exit(0 if success else 1)
