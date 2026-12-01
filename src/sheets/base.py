from abc import ABC, abstractmethod
from typing import List, Dict, Any
import logging
from src.models import Opportunity

logger = logging.getLogger("OpportunityRadar.Sheets")

SHEET_COLUMNS = [
    "Date Found",
    "Track",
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


class BaseSheetsLogger(ABC):
    @abstractmethod
    def append_opportunities(self, opportunities: List[Opportunity]) -> int:
        """Appends opportunities to the destination and returns number of rows written."""
        pass
