"""The token-savings lines tessera, cctao and ccwuji append to `<state root>/<tool folder>/savings.jsonl`.

The default state root is ~/.local/state for tessera and cctao, and $XDG_STATE_HOME for ccwuji (~/.local/state when
that is unset, empty or relative).

Read-only: the files are opened for reading and never written, truncated or locked.
"""
import json
import os.path
import re
from datetime import datetime, timezone
from pathlib import Path

# (label the panel prints, the tool's folder under the state root), in the panel's order.
TOOLS = (("ts", "tessera"), ("cctao", "cctao"), ("ccwuji", "ccwuji"))

# RFC 3339 in UTC, ASCII digits only: fromisoformat alone also takes naive and basic-form times, and rejects second 60.
_UTC_TIME = re.compile(
    r"([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt ]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]+))?(?:[Zz]|\+00:00)")


def read_savings(state_root: Path | None = None) -> list[dict]:
    """Every good line of each tool's savings.jsonl, in TOOLS order then file order, as
    {"tool": label, "time": epoch float, "folder": str, "saving": baseline_tokens - output_tokens}.
    state_root is every tool's root when given, else each tool's default root (the module docstring), read from the
    environment at call time. A missing or unreadable file gives no records for its tool; a bad line is skipped."""
    records = []
    for label, folder in TOOLS:
        root = _default_root(folder) if state_root is None else Path(state_root)
        try:
            with open(root / folder / "savings.jsonl", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except OSError:
            continue
        records += [{"tool": label, **rec} for rec in map(_parse, lines) if rec]
    return records


def _default_root(folder):
    """The paths SPEC-deck-savings "Source" names: tessera and cctao under ~/.local/state; ccwuji by Wuji's XDG rule
    ($XDG_STATE_HOME when set to an absolute path, else ~/.local/state)."""
    xdg = os.environ.get("XDG_STATE_HOME", "")
    if folder == "ccwuji" and os.path.isabs(xdg):
        return Path(xdg)
    return Path.home() / ".local" / "state"


def _tokens(value):
    """value when it is a JSON integer, else None: a float (1500.0 too) or a bool is not a token count."""
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _time(value):
    """The epoch seconds of an RFC 3339 UTC time string, else None.

    Accepted: `YYYY-MM-DD`, then `T`, `t` or a space, then `HH:MM:SS` with an optional `.fraction` of any number of
    ASCII digits, ending `Z`, `z` or `+00:00`. The fraction is truncated to whole microseconds, never rounded up. The
    returned float keeps the exact microsecond for UTC days 1697-10-17 to 2242-03-15 and the UTC day for 1425-08-04 to
    2514-05-29; outside that a `.999999` time can round into the next second, and at 23:59:59 into the next day. The
    deck shows only the last seven days, well inside both ranges.
    Second 60 at 23:59 is read as a leap second on any date (no table of inserted leap
    seconds is kept) and counts as 23:59:59 plus the fraction on that UTC day: `23:59:60.5Z` gives the epoch of
    `23:59:59.5Z`.
    None: a non-string, a naive time, any other offset (`-00:00` and `+0000` too), the basic form
    (`20261120T120000Z`), non-ASCII digits, a date or time out of range (month 13, hour 24, `:61`), and `:60` at
    any minute but 23:59."""
    match = _UTC_TIME.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    year, month, day, hour, minute, second = map(int, match.groups()[:6])
    if second == 60:
        if (hour, minute) != (23, 59):
            return None
        second = 59
    microsecond = int(((match[7] or "") + "000000")[:6])
    try:
        at = datetime(year, month, day, hour, minute, second, microsecond, tzinfo=timezone.utc)
    except ValueError:
        return None
    return at.timestamp()


def _parse(line):
    """One line's {"time", "folder", "saving"}, or None when the line is bad; folder must be an absolute path and
    session a non-empty string."""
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
    if not isinstance(obj.get("session"), str) or not obj["session"]:
        return None
    return {"time": at, "folder": folder, "saving": baseline - output}
