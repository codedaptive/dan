"""A unit's review record and review budget, read from the worktree's guard file.

The file is bin/zone-tool's codeteam-test-guards.json: "reviews" is the list review-limit.py
appends; `zone-tool grant <worktree> review <unit>` adds to grants["review <unit>"], and the
PreToolUse hook adds to spent["review <unit>"] when it lets a review past the limit on a grant.
"""
import json
from pathlib import Path


def _count(table, key: str) -> int:
    try:
        return int(table.get(key, 0)) if isinstance(table, dict) else 0
    except (TypeError, ValueError):
        return 0


def review_state(path: Path, unit: str) -> tuple[list, int, int]:
    """(reviews, grants, spent) for unit, its name's whitespace collapsed; a missing, unreadable
    or ill-typed part reads as [] or 0."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return [], 0, 0
    if not isinstance(data, dict):
        return [], 0, 0
    key = "review " + " ".join(unit.split())
    reviews = data.get("reviews")
    return (reviews if isinstance(reviews, list) else [],
            _count(data.get("grants"), key), _count(data.get("spent"), key))
