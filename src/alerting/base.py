from abc import ABC, abstractmethod
from typing import List
import logging
from src.models import Opportunity

logger = logging.getLogger("OpportunityRadar.Alerting")


class BaseNotifier(ABC):
    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def send_digest(self, opportunities: List[Opportunity]) -> bool:
        """Dispatches opportunity digest. Returns True if successful."""
        pass
