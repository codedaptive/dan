"""A unit's review record and review grants, read from the worktree's guard file.

The file is bin/zone-tool's codeteam-test-guards.json: "reviews" is the list review-limit.py
appends; `zone-tool grant <worktree> review <unit>` adds to grants["review <unit>"].
"""
import json
from pathlib import Path


def review_state(path: Path, unit: str) -> tuple[list, int]:
    """(reviews, grants for unit); a missing, unreadable or ill-typed part reads as [] or 0."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return [], 0
    if not isinstance(data, dict):
        return [], 0
    reviews = data.get("reviews")
    grants = data.get("grants")
    try:
        grant = int(grants.get(f"review {unit}", 0)) if isinstance(grants, dict) else 0
    except (TypeError, ValueError):
        grant = 0
    return (reviews if isinstance(reviews, list) else []), grant
