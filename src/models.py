from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Dict, Any, Optional


@dataclass
class RawSignal:
    id: str
    title: str
    body: str
    source: str
    url: str
    track: str  # "Facebook Ads" or "AI/Tech"
    published_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Opportunity:
    """
    Directly maps to the 12 target Google Sheet columns:
    1. Date Found
    2. Track
    3. Opportunity / Trend Title
    4. Target Vertical
    5. Demand Score (1-10)
    6. Saturation Score (1-10)
    7. Net Opportunity Score
    8. Why It's Unsaturated (Market Gap)
    9. Actionable Angle / Execution
    10. Source & Signal Link
    11. Alert Sent
    12. Status
    """
    date_found: str
    track: str
    title: str
    target_vertical: str
    demand_score: int
    saturation_score: int
    net_opportunity_score: float
    why_unsaturated: str
    actionable_angle: str
    source_url: str
    alert_sent: str = "No"
    status: str = "New"

    @classmethod
    def calculate_net_score(cls, demand: int, saturation: int) -> float:
        """
        Net Opportunity Score Formula:
        High demand combined with low saturation yields a high opportunity score.
        Formula: round(demand * 1.3 - saturation * 0.7, 1)
        Clamped to [1.0, 10.0].
        """
        raw_score = (demand * 1.3) - (saturation * 0.7)
        clamped = max(1.0, min(10.0, raw_score))
        return round(clamped, 1)

    def to_sheet_row(self) -> List[Any]:
        """Returns row matching exactly the 12 columns in Google Sheet"""
        return [
            self.date_found,
            self.track,
            self.title,
            self.target_vertical,
            int(self.demand_score),
            int(self.saturation_score),
            float(self.net_opportunity_score),
            self.why_unsaturated,
            self.actionable_angle,
            self.source_url,
            self.alert_sent,
            self.status
        ]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RadarReport:
    run_date: str
    signals_scanned: int
    opportunities_found: int
    opportunities: List[Opportunity]
    alerts_dispatched: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_date": self.run_date,
            "signals_scanned": self.signals_scanned,
            "opportunities_found": self.opportunities_found,
            "alerts_dispatched": self.alerts_dispatched,
            "opportunities": [opp.to_dict() for opp in self.opportunities]
        }
