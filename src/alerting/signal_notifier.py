from typing import List, Optional
from src.alerting.base import BaseNotifier, logger
from src.models import Opportunity


class SignalNotifier(BaseNotifier):
    """
    Signal notifier stub.
    Ready for future activation via signal-cli REST daemon or webhook gateway.
    """
    def __init__(self, endpoint: Optional[str] = None):
        super().__init__(name="Signal-Notifier")
        self.endpoint = endpoint

    def send_digest(self, opportunities: List[Opportunity]) -> bool:
        if not self.endpoint:
            logger.info("Signal notifier not configured. Stub ready.")
            return False
        # Implementation placeholder for signal-cli REST API
        return True
