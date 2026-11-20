"""The worktree's guard file as review-limit.py's writers read it, just before they replace it.

The file is bin/zone-tool's codeteam-test-guards.json, which also holds zone-tool's run budgets,
grants and log. A missing file reads as the full shape; a present file gains only the keys it
lacks. A file that is not a JSON object, or whose reviews, spent or log has the wrong type, reads
as None so the writer leaves it as it is rather than replace what zone-tool keeps there.
"""
import json
from pathlib import Path

SHAPE = {"checks": dict, "whole": dict, "grants": dict, "log": list, "reviews": list, "spent": dict}
CHECKED = ("reviews", "spent", "log")


def read_guards(path: Path) -> dict | None:
    """The guard file's object with every SHAPE key present, or None when it must not be written."""
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        data = {}
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    for key, kind in SHAPE.items():
        data.setdefault(key, kind())
    return data if all(isinstance(data[key], SHAPE[key]) for key in CHECKED) else None
