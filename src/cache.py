import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.constants import (
    CACHE_DIR_NAME,
    ISO_DATE_FORMAT,
    SIGNAL_STATE_FILENAME,
    TEXT_ENCODING,
)
from config.settings import settings
from src.models import RawSignal

CACHE_LOGGER_NAME = "OpportunityRadar.Cache"
RISING_MOMENTUM_MIN_SEEN_COUNT = 2
MOMENTUM_NEW = "new"
MOMENTUM_RISING = "rising"
# The cache stores structured identity/momentum metadata only — never
# raw titles, bodies, URLs, or other noisy scraped content — so it
# stays small. Anything outside this field set is dropped on load/save.
STRUCTURED_ENTRY_FIELDS = (
    "first_seen",
    "last_seen",
    "seen_count",
    "track",
    "source",
)
MAX_STRUCTURED_TEXT_CHARS = 80
logger = logging.getLogger(CACHE_LOGGER_NAME)


def _parse_seen_date(value: Any) -> Optional[date]:
    """Parse a stored first/last-seen value (date or legacy datetime)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _structured_entry(raw: Any) -> Optional[Dict[str, Any]]:
    """Return only the structured fields of one entry, or None if noisy.

    Entries without parseable seen-dates are dropped rather than kept
    forever, and free-text fields are truncated to a short label.
    """
    if not isinstance(raw, dict):
        return None
    first_seen = _parse_seen_date(raw.get("first_seen"))
    last_seen = _parse_seen_date(raw.get("last_seen"))
    if first_seen is None or last_seen is None:
        return None
    try:
        seen_count = max(1, int(raw.get("seen_count", 1)))
    except (TypeError, ValueError):
        seen_count = 1
    entry: Dict[str, Any] = {
        "first_seen": first_seen.strftime(ISO_DATE_FORMAT),
        "last_seen": last_seen.strftime(ISO_DATE_FORMAT),
        "seen_count": seen_count,
    }
    for field_name in ("track", "source"):
        value = raw.get(field_name)
        if isinstance(value, str) and value:
            entry[field_name] = value[:MAX_STRUCTURED_TEXT_CHARS]
    return {name: entry[name] for name in STRUCTURED_ENTRY_FIELDS if name in entry}


class SignalStateCache:
    """
    Structured, bounded JSON cache in `data/cache/signal_state.json`
    (gitignored; in production this state lives only in the private
    deployment, never in the public repository).

    Deduplicates signals within a run and tracks `first_seen`,
    `last_seen`, `seen_count`, and momentum across runs. Only the
    structured fields in STRUCTURED_ENTRY_FIELDS are stored — no raw
    signal content — entries not seen within the retention window are
    pruned, and a hard entry cap bounds the file size.
    """

    def __init__(
        self,
        cache_path: Optional[Path] = None,
        retention_days: Optional[int] = None,
        max_entries: Optional[int] = None,
    ):
        self.cache_path = cache_path or (
            settings.data_dir / CACHE_DIR_NAME / SIGNAL_STATE_FILENAME
        )
        self.retention_days = (
            settings.signal_cache_retention_days
            if retention_days is None
            else retention_days
        )
        self.max_entries = (
            settings.signal_cache_max_entries
            if max_entries is None
            else max_entries
        )
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.state: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if not self.cache_path.exists():
            return {}
        try:
            with open(self.cache_path, "r", encoding=TEXT_ENCODING) as f:
                data = json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load signal cache at {self.cache_path}: {e}")
            return {}
        if not isinstance(data, dict):
            return {}
        state: Dict[str, Dict[str, Any]] = {}
        for signal_id, raw_entry in data.items():
            if not isinstance(signal_id, str) or not signal_id:
                continue
            entry = _structured_entry(raw_entry)
            if entry is not None:
                state[signal_id] = entry
        return state

    def _prune(self, today: date) -> None:
        """Drop stale entries, then enforce the hard entry cap."""
        if self.retention_days > 0:
            cutoff = today - timedelta(days=self.retention_days)
            self.state = {
                signal_id: entry
                for signal_id, entry in self.state.items()
                if (_parse_seen_date(entry.get("last_seen")) or cutoff) >= cutoff
            }
        if self.max_entries > 0 and len(self.state) > self.max_entries:
            newest_first = sorted(
                self.state.items(),
                key=lambda item: item[1].get("last_seen", ""),
                reverse=True,
            )
            self.state = dict(newest_first[: self.max_entries])

    def save(self) -> None:
        self._prune(datetime.now(timezone.utc).date())
        try:
            with open(self.cache_path, "w", encoding=TEXT_ENCODING) as f:
                # Compact separators: this is machine state, not a document.
                json.dump(
                    self.state,
                    f,
                    separators=(",", ":"),
                    sort_keys=True,
                )
        except Exception as e:
            logger.warning(f"Failed to save signal cache at {self.cache_path}: {e}")

    def update_and_deduplicate(
        self, signals: List[RawSignal], persist: bool = True
    ) -> List[RawSignal]:
        today = datetime.now(timezone.utc).date()
        today_iso = today.strftime(ISO_DATE_FORMAT)
        seen_in_run = set()
        deduped: List[RawSignal] = []

        for sig in signals:
            if sig.id in seen_in_run:
                continue
            seen_in_run.add(sig.id)

            entry = self.state.get(sig.id)
            if entry is None:
                entry = {
                    "first_seen": today_iso,
                    "last_seen": today_iso,
                    "seen_count": 1,
                    "track": sig.track[:MAX_STRUCTURED_TEXT_CHARS],
                    "source": sig.source[:MAX_STRUCTURED_TEXT_CHARS],
                }
                momentum = MOMENTUM_NEW
            else:
                entry["last_seen"] = today_iso
                entry["seen_count"] = int(entry.get("seen_count", 0)) + 1
                momentum = (
                    MOMENTUM_RISING
                    if entry["seen_count"] >= RISING_MOMENTUM_MIN_SEEN_COUNT
                    else MOMENTUM_NEW
                )

            self.state[sig.id] = entry

            sig.engagement_velocity["first_seen"] = entry["first_seen"]
            sig.engagement_velocity["last_seen"] = entry["last_seen"]
            sig.engagement_velocity["seen_count"] = entry["seen_count"]
            sig.engagement_velocity["momentum"] = momentum
            deduped.append(sig)

        if persist:
            self.save()

        return deduped
