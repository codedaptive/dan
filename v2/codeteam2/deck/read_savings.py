"""The token-savings lines tessera, cctao and ccwuji append to `<state root>/<tool folder>/savings.jsonl`.

The default state root is ~/.local/state for tessera and cctao, and $XDG_STATE_HOME for ccwuji (~/.local/state when
that is unset, empty or relative).

Read-only: the files are opened for reading and never written, truncated or locked.
"""
import json
import os.path
from pathlib import Path

from dan.timefmt.utc import utc_epoch

# (label the panel prints, the tool's folder under the state root), in the panel's order.
TOOLS = (("ts", "tessera"), ("cctao", "cctao"), ("ccwuji", "ccwuji"))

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


def _parse(line):
    """One line's {"time", "folder", "saving"}, or None when the line is bad; folder must be an absolute path and
    session a non-empty string."""
    try:
        obj = json.loads(line)
    except (ValueError, RecursionError):     # older Pythons' json raises RecursionError on deeply nested input
        return None
    if not isinstance(obj, dict):
        return None
    at, folder = utc_epoch(obj.get("time")), obj.get("folder")
    output, baseline = _tokens(obj.get("output_tokens")), _tokens(obj.get("baseline_tokens"))
    if at is None or not isinstance(folder, str) or not os.path.isabs(folder) or output is None or baseline is None:
        return None
    if not isinstance(obj.get("session"), str) or not obj["session"]:
        return None
    return {"time": at, "folder": folder, "saving": baseline - output}
