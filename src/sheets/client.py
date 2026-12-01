import os
import json
from pathlib import Path
from typing import List, Optional
import gspread
from google.oauth2.service_account import Credentials
from src.sheets.base import BaseSheetsLogger, SHEET_COLUMNS, logger
from src.models import Opportunity
from config.settings import settings

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]


class GoogleSheetsClient(BaseSheetsLogger):
    def __init__(
        self,
        sheet_id: str,
        worksheet_name: str = "Sheet1",
        service_account_file: Optional[str] = None,
        service_account_json: Optional[str] = None
    ):
        self.sheet_id = sheet_id
        self.worksheet_name = worksheet_name
        self.service_account_file = service_account_file
        self.service_account_json = service_account_json
        self.client: Optional[gspread.Client] = None
        self.worksheet: Optional[gspread.Worksheet] = None

    def connect(self):
        """Authenticates with Google Cloud and opens the target spreadsheet."""
        credentials = None

        # 1. Try JSON string from environment variable (ideal for GitHub Actions secret)
        if self.service_account_json:
            try:
                info = json.loads(self.service_account_json)
                credentials = Credentials.from_service_account_info(info, scopes=SCOPES)
                logger.info("Authenticated using GOOGLE_SERVICE_ACCOUNT_JSON environment string.")
            except Exception as e:
                logger.error(f"Failed to parse GOOGLE_SERVICE_ACCOUNT_JSON: {e}")

        # 2. Try file path
        if not credentials and self.service_account_file:
            key_path = Path(self.service_account_file)
            if not key_path.is_absolute():
                key_path = settings.base_dir / key_path

            if key_path.exists():
                try:
                    credentials = Credentials.from_service_account_file(str(key_path), scopes=SCOPES)
                    logger.info(f"Authenticated using service account key file: {key_path}")
                except Exception as e:
                    logger.error(f"Failed to load service account file {key_path}: {e}")
            else:
                logger.warning(f"Service account file not found at {key_path}")

        if not credentials:
            raise FileNotFoundError(
                "No valid Google Service Account credentials found. "
                "Provide GOOGLE_SERVICE_ACCOUNT_JSON or place service account credentials at credentials.json."
            )

        self.client = gspread.authorize(credentials)
        sheet = self.client.open_by_key(self.sheet_id)
        
        try:
            self.worksheet = sheet.worksheet(self.worksheet_name)
        except gspread.exceptions.WorksheetNotFound:
            logger.info(f"Worksheet '{self.worksheet_name}' not found. Using the first sheet.")
            self.worksheet = sheet.get_worksheet(0)

        self._ensure_headers()

    def _ensure_headers(self):
        """Checks row 1 for required columns. If empty or missing, populates them."""
        if not self.worksheet:
            return

        existing_values = self.worksheet.row_values(1)
        if not existing_values:
            logger.info("Initializing Google Sheet header row with 12 target columns...")
            self.worksheet.append_row(SHEET_COLUMNS, value_input_option="USER_ENTERED")
        else:
            logger.info(f"Existing Google Sheet headers detected: {len(existing_values)} columns.")

    def append_opportunities(self, opportunities: List[Opportunity]) -> int:
        if not opportunities:
            return 0

        if not self.worksheet:
            self.connect()

        # Check existing titles to prevent duplicate spamming
        existing_records = self.worksheet.col_values(3)  # Column C = Opportunity Title
        existing_titles = set(t.strip().lower() for t in existing_records if t)

        rows_to_append = []
        for opp in opportunities:
            if opp.title.strip().lower() in existing_titles:
                logger.info(f"Skipping duplicate title already in sheet: '{opp.title}'")
                continue
            rows_to_append.append(opp.to_sheet_row())

        if not rows_to_append:
            logger.info("No new unique opportunities to append to Google Sheet.")
            return 0

        logger.info(f"Appending {len(rows_to_append)} rows to Google Sheet [{self.sheet_id}]...")
        self.worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        logger.info("Successfully appended opportunities to Google Sheet.")
        return len(rows_to_append)
