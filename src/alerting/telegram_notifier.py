import requests
from http import HTTPStatus
from typing import List, Optional
from src.alerting.base import BaseNotifier, logger
from src.models import Opportunity
from config.settings import settings


class TelegramNotifier(BaseNotifier):
    """
    Telegram Bot notifier stub.
    Ready for future activation by setting TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
    """
    API_URL = "https://api.telegram.org/bot{token}/sendMessage"
    REQUEST_TIMEOUT_SECONDS = 10
    PARSE_MODE = "Markdown"

    def __init__(self, token: Optional[str] = None, chat_id: Optional[str] = None):
        super().__init__(name="Telegram-Notifier")
        self.token = token or settings.telegram_bot_token
        self.chat_id = chat_id or settings.telegram_chat_id

    def send_digest(self, opportunities: List[Opportunity]) -> bool:
        if not (self.token and self.chat_id):
            logger.info("Telegram notifier not configured (TELEGRAM_BOT_TOKEN or CHAT_ID missing). Stub ready.")
            return False

        if not opportunities:
            return False

        try:
            top_opp = max(opportunities, key=lambda o: o.net_opportunity_score)
            msg = (
                f"🎯 *Radar Digest: {len(opportunities)} New Opportunities*\n\n"
                f"🔥 *Top Pick:* {top_opp.title}\n"
                f"📊 *Net Score:* {top_opp.net_opportunity_score}/10 (Demand: {top_opp.demand_score}, Saturation: {top_opp.saturation_score})\n"
                f"💡 *Gap:* {top_opp.why_unsaturated}\n"
                f"🚀 *Angle:* {top_opp.actionable_angle}\n"
                f"🔗 [View Source]({top_opp.source_url})"
            )
            resp = requests.post(
                self.API_URL.format(token=self.token),
                json={"chat_id": self.chat_id, "text": msg, "parse_mode": self.PARSE_MODE},
                timeout=self.REQUEST_TIMEOUT_SECONDS
            )
            return resp.status_code == HTTPStatus.OK
        except Exception as e:
            logger.error(f"Telegram dispatch failed: {e}")
            return False
