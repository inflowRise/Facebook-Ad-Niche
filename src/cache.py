import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from config.settings import settings
from src.models import RawSignal

logger = logging.getLogger("OpportunityRadar.Cache")


class SignalStateCache:
    """
    Lightweight JSON-backed local cache in `data/cache/signal_state.json` (gitignored).
    Deduplicates signals within a run and tracks `first_seen`, `last_seen`, `seen_count`,
    and `momentum` across runs.
    """

    def __init__(self, cache_path: Optional[Path] = None):
        self.cache_path = cache_path or (settings.data_dir / "cache" / "signal_state.json")
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.state: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if not self.cache_path.exists():
            return {}
        try:
            with open(self.cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception as e:
            logger.warning(f"Failed to load signal cache at {self.cache_path}: {e}")
            return {}

    def save(self) -> None:
        try:
            with open(self.cache_path, "w", encoding="utf-8") as f:
                json.dump(self.state, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save signal cache at {self.cache_path}: {e}")

    def update_and_deduplicate(self, signals: List[RawSignal], persist: bool = True) -> List[RawSignal]:
        now_iso = datetime.utcnow().isoformat()
        seen_in_run = set()
        deduped: List[RawSignal] = []

        for sig in signals:
            if sig.id in seen_in_run:
                continue
            seen_in_run.add(sig.id)

            entry = self.state.get(sig.id)
            if entry is None:
                entry = {
                    "first_seen": now_iso,
                    "last_seen": now_iso,
                    "seen_count": 1,
                    "track": sig.track,
                    "source": sig.source,
                }
                momentum = "new"
            else:
                entry["last_seen"] = now_iso
                entry["seen_count"] = int(entry.get("seen_count", 0)) + 1
                momentum = "rising" if entry["seen_count"] >= 2 else "new"

            self.state[sig.id] = entry

            sig.engagement_velocity["first_seen"] = entry["first_seen"]
            sig.engagement_velocity["last_seen"] = entry["last_seen"]
            sig.engagement_velocity["seen_count"] = entry["seen_count"]
            sig.engagement_velocity["momentum"] = momentum
            deduped.append(sig)

        if persist:
            self.save()

        return deduped
