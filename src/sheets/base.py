from abc import ABC, abstractmethod
from typing import List, Dict, Optional
import logging
from src.models import Opportunity

logger = logging.getLogger("OpportunityRadar.Sheets")

SHEET_COLUMNS = [
    "Date Found",
    "Opportunity / Trend Title",
    "Target Vertical",
    "Demand Score (1-10)",
    "Saturation Score (1-10)",
    "Net Opportunity Score",
    "Why It's Unsaturated (Market Gap)",
    "Actionable Angle / Execution",
    "Source & Signal Link",
    "Alert Sent",
    "Status"
]

DEFAULT_TRACK_WORKSHEETS: Dict[str, str] = {
    "Facebook Ads": "FacebookAd",
    "facebook_ads": "FacebookAd",
    "AI/Tech": "Tech",
    "ai_tech": "Tech",
}


def resolve_worksheet_for_track(
    track: str,
    track_worksheets: Optional[Dict[str, str]] = None,
    fallback: str = "FacebookAd"
) -> str:
    """Maps an Opportunity track string to its target Google Sheet tab name."""
    mapping = {**DEFAULT_TRACK_WORKSHEETS, **(track_worksheets or {})}
    if track in mapping:
        return mapping[track]

    normalized = (track or "").strip().lower()
    for key, sheet_name in mapping.items():
        if key.strip().lower() == normalized:
            return sheet_name

    if "facebook" in normalized or "fb" in normalized:
        return mapping.get("Facebook Ads", "FacebookAd")
    if "tech" in normalized or "ai" in normalized:
        return mapping.get("AI/Tech", "Tech")

    return fallback


class BaseSheetsLogger(ABC):
    @abstractmethod
    def append_opportunities(self, opportunities: List[Opportunity]) -> int:
        """Appends opportunities to the destination and returns number of rows written."""
        pass
