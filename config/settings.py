import os
import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Optional
from dotenv import load_dotenv

# Base project paths
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
DATA_DIR = BASE_DIR / "data"

# Auto-load .env if present
load_dotenv(BASE_DIR / ".env")


@dataclass
class Settings:
    # Environment mode
    dry_run: bool = field(default_factory=lambda: os.getenv("DRY_RUN", "false").lower() in ("true", "1", "yes"))
    mock_mode: bool = field(default_factory=lambda: os.getenv("MOCK_MODE", "false").lower() in ("true", "1", "yes"))

    # Tracks
    radar_tracks_raw: str = field(default_factory=lambda: os.getenv("RADAR_TRACKS", "facebook_ads,ai_tech"))
    
    @property
    def tracks(self) -> List[str]:
        return [t.strip().lower() for t in self.radar_tracks_raw.split(",") if t.strip()]

    # Limits and thresholds
    min_net_score_alert: float = field(
        default_factory=lambda: float(os.getenv("MIN_NET_SCORE_ALERT", "5.0"))
    )
    max_opportunities_per_run: int = field(
        default_factory=lambda: int(os.getenv("MAX_OPPORTUNITIES_PER_RUN", "15"))
    )

    # AI API Keys & Models
    gemini_api_key: Optional[str] = field(default_factory=lambda: os.getenv("GEMINI_API_KEY") or None)
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3-flash-preview"))

    openrouter_api_key: Optional[str] = field(default_factory=lambda: os.getenv("OPENROUTER_API_KEY") or None)
    openrouter_model: str = field(
        default_factory=lambda: os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.3-70b-instruct:free")
    )

    # Google Sheets
    google_sheet_id: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEET_ID", "1yHkzeHVN8vHqWZ1ZjDV1ppgUaiLB3cbh7TjzNPU-fJs")
    )
    google_sheet_worksheet: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEET_WORKSHEET", "FacebookAd")
    )
    google_sheet_facebook_worksheet: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEET_FACEBOOK_WORKSHEET", "FacebookAd")
    )
    google_sheet_tech_worksheet: str = field(
        default_factory=lambda: os.getenv("GOOGLE_SHEET_TECH_WORKSHEET", "Tech")
    )
    google_service_account_file: Optional[str] = field(
        default_factory=lambda: os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials.json")
    )
    google_service_account_json: Optional[str] = field(
        default_factory=lambda: os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON") or None
    )

    # SMTP / Alerts
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", "smtp.gmail.com"))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_user: Optional[str] = field(default_factory=lambda: os.getenv("SMTP_USER") or None)
    smtp_password: Optional[str] = field(default_factory=lambda: os.getenv("SMTP_PASSWORD") or None)
    email_from: Optional[str] = field(default_factory=lambda: os.getenv("EMAIL_FROM") or os.getenv("SMTP_USER"))
    email_to: Optional[str] = field(default_factory=lambda: os.getenv("EMAIL_TO") or None)

    # Telegram Future Stub
    telegram_bot_token: Optional[str] = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN") or None)
    telegram_chat_id: Optional[str] = field(default_factory=lambda: os.getenv("TELEGRAM_CHAT_ID") or None)

    # API-First Scraper Credentials (Optional; scrapers fall back to public feeds if unset)
    meta_access_token: Optional[str] = field(
        default_factory=lambda: os.getenv("META_ACCESS_TOKEN") or os.getenv("META_AD_LIBRARY_ACCESS_TOKEN") or None
    )
    meta_api_version: str = field(default_factory=lambda: os.getenv("META_API_VERSION", "v21.0"))
    reddit_client_id: Optional[str] = field(default_factory=lambda: os.getenv("REDDIT_CLIENT_ID") or None)
    reddit_client_secret: Optional[str] = field(default_factory=lambda: os.getenv("REDDIT_CLIENT_SECRET") or None)
    reddit_user_agent: str = field(default_factory=lambda: os.getenv("REDDIT_USER_AGENT", "OpportunityRadar/1.0"))
    serpapi_api_key: Optional[str] = field(default_factory=lambda: os.getenv("SERPAPI_API_KEY") or None)
    serpapi_daily_limit: int = field(default_factory=lambda: int(os.getenv("SERPAPI_DAILY_LIMIT", "5")))

    # Directories
    base_dir: Path = BASE_DIR
    output_dir: Path = OUTPUT_DIR
    data_dir: Path = DATA_DIR

    def ensure_directories(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)


# Singleton instance
settings = Settings()
settings.ensure_directories()
