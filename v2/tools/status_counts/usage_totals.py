"""Token totals of one transcript in a window, from the usage on its assistant records."""

from collections.abc import Iterable
from datetime import datetime, timezone

from status_counts.when import when

_FIELDS = {
    "input": "input_tokens",
    "output": "output_tokens",
    "cache_read": "cache_read_input_tokens",
    "cache_write": "cache_creation_input_tokens",
}


def usage_totals(records: Iterable[dict], start: datetime, end: datetime) -> dict:
    """{"input", "output", "cache_read", "cache_write", "calls"} over assistant messages in [start, end)."""
    # One message is written as several records (one per content block) carrying the same usage,
    # so each message id counts once, keeping the largest value of each field across its repeats.
    by_message: dict = {}
    for position, record in enumerate(records):
        if record.get("type") != "assistant":
            continue
        message = record.get("message") or {}
        usage = message.get("usage")
        moment = when(record.get("timestamp"), timezone.utc)
        if not isinstance(usage, dict) or moment is None or not start <= moment < end:
            continue
        key = message.get("id") or record.get("uuid") or position
        seen = by_message.setdefault(key, dict.fromkeys(_FIELDS, 0))
        for name, field in _FIELDS.items():
            seen[name] = max(seen[name], usage.get(field) or 0)
    totals = {name: sum(seen[name] for seen in by_message.values()) for name in _FIELDS}
    totals["calls"] = len(by_message)
    return totals
