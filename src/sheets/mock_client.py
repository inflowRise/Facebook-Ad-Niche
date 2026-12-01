import csv
import json
from datetime import datetime
from pathlib import Path
from typing import List
from src.sheets.base import BaseSheetsLogger, SHEET_COLUMNS, logger
from src.models import Opportunity
from config.settings import settings


class MockSheetsLogger(BaseSheetsLogger):
    """
    Simulates Google Sheets row appending for dry-runs and tests.
    Validates the 12 target columns, outputs a readable console table,
    and logs artifacts to the local output/ directory.
    """
    def __init__(self, output_dir: Path = None):
        self.output_dir = output_dir or settings.output_dir

    def append_opportunities(self, opportunities: List[Opportunity]) -> int:
        if not opportunities:
            logger.info("[MockSheets] No opportunities to log.")
            return 0

        self.output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

        # 1. Validate Columns & Rows
        rows = [opp.to_sheet_row() for opp in opportunities]
        for idx, row in enumerate(rows):
            assert len(row) == len(SHEET_COLUMNS), (
                f"Row {idx} has {len(row)} elements, expected {len(SHEET_COLUMNS)} columns!"
            )

        # 2. Print readable summary
        print("\n" + "=" * 90)
        print(" [DRY-RUN / MOCK MODE] TARGET GOOGLE SHEET ROW PREVIEW (12 COLUMNS)")
        print("=" * 90)
        for i, opp in enumerate(opportunities, start=1):
            print(f"Row {i}:")
            print(f"  • Date Found:             {opp.date_found}")
            print(f"  • Track:                  {opp.track}")
            print(f"  • Opportunity Title:      {opp.title}")
            print(f"  • Target Vertical:        {opp.target_vertical}")
            print(f"  • Demand Score (1-10):    {opp.demand_score}")
            print(f"  • Saturation Score (1-10):{opp.saturation_score}")
            print(f"  • Net Opportunity Score:  {opp.net_opportunity_score}")
            print(f"  • Why It's Unsaturated:   {opp.why_unsaturated}")
            print(f"  • Actionable Angle:       {opp.actionable_angle}")
            print(f"  • Source & Signal Link:   {opp.source_url}")
            print(f"  • Alert Sent:             {opp.alert_sent}")
            print(f"  • Status:                 {opp.status}")
            print("-" * 90)

        # 3. Save CSV backup
        csv_file = self.output_dir / f"mock_sheet_rows_{timestamp}.csv"
        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(SHEET_COLUMNS)
            writer.writerows(rows)

        # 4. Save JSON backup
        json_file = self.output_dir / f"mock_sheet_rows_{timestamp}.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump([opp.to_dict() for opp in opportunities], f, indent=2)

        # Also save latest pointer
        latest_csv = self.output_dir / "latest_sheet_preview.csv"
        with open(latest_csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(SHEET_COLUMNS)
            writer.writerows(rows)

        logger.info(f"[MockSheets] Simulated {len(rows)} rows written. Saved locally to: {latest_csv}")
        return len(rows)
