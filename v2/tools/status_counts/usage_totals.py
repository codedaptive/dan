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
        usage = _window_usage(record, start, end)
        if usage is None:
            continue
        key = (record.get("message") or {}).get("id") or record.get("uuid") or position
        seen = by_message.setdefault(key, dict.fromkeys(_FIELDS, 0))
        for name, field in _FIELDS.items():
            seen[name] = max(seen[name], usage.get(field) or 0)
    totals = {name: sum(seen[name] for seen in by_message.values()) for name in _FIELDS}
    totals["calls"] = len(by_message)
    return totals


def _window_usage(record: dict, start: datetime, end: datetime) -> dict | None:
    """The record's message usage when it is an assistant record with a usage dict timed in [start, end); else None."""
    if record.get("type") != "assistant":
        return None
    usage = (record.get("message") or {}).get("usage")
    moment = when(record.get("timestamp"), timezone.utc)
    if not isinstance(usage, dict) or moment is None or not start <= moment < end:
        return None
    return usage
