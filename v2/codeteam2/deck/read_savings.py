"""The token-savings lines tessera, temperare and mortar append to `<state root>/<tool folder>/savings.jsonl`.

Read-only: the files are opened for reading and never written, truncated or locked.
"""
import json
import os.path
import re
from datetime import datetime, timedelta
from pathlib import Path

# (label the panel prints, the tool's folder under the state root), in the panel's order.
TOOLS = (("ts", "tessera"), ("tm", "temperare"), ("mr", "mortar"))

# The only time shape a line may carry; fromisoformat alone also takes naive, basic-form and space-separated times.
_UTC_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|\+00:00)")


def read_savings(state_root) -> list[dict]:
    """Every good line of each tool's savings.jsonl, in TOOLS order then file order, as
    {"tool": label, "time": epoch float, "folder": str, "saving": baseline_tokens - output_tokens}.
    A missing or unreadable file gives no records for its tool; a bad line is skipped."""
    records = []
    for label, folder in TOOLS:
        try:
            with open(Path(state_root) / folder / "savings.jsonl", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except OSError:
            continue
        records += [{"tool": label, **rec} for rec in map(_parse, lines) if rec]
    return records


def _tokens(value):
    """value when it is a JSON integer, else None: a float (1500.0 too) or a bool is not a token count."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _time(value):
    """The epoch seconds of an extended RFC 3339 UTC time string, `YYYY-MM-DDTHH:MM:SS` with an optional `.fraction`
    and ending `Z` or `+00:00`, else None. Bad: a non-string, a naive time, any other offset (`-00:00` and `+0000`
    too), the basic form (`20261120T120000Z`), a space for the `T`, non-ASCII digits, and a date or time out of range
    (month 13)."""
    if not isinstance(value, str) or not _UTC_TIME.fullmatch(value):
        return None
    try:
        at = datetime.fromisoformat(value)
    except ValueError:
        return None
    return at.timestamp() if at.utcoffset() == timedelta(0) else None


def _parse(line):
    """One line's {"time", "folder", "saving"}, or None when the line is bad; folder must be an absolute path."""
    try:
        obj = json.loads(line)
    except (ValueError, RecursionError):     # older Pythons' json raises RecursionError on deeply nested input
        return None
    if not isinstance(obj, dict):
        return None
    at, folder = _time(obj.get("time")), obj.get("folder")
    output, baseline = _tokens(obj.get("output_tokens")), _tokens(obj.get("baseline_tokens"))
    if at is None or not isinstance(folder, str) or not os.path.isabs(folder) or output is None or baseline is None:
        return None
    return {"time": at, "folder": folder, "saving": baseline - output}
