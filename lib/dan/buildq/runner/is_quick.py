from __future__ import annotations

from dan.buildq.runner.constants import QUICK_WALL_S
from dan.buildq.runner.history import History
from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.median import median


def is_quick(job: dict, history: History) -> bool:
    """Whether a job takes seconds and may start in the quick lane: a cargo slot build (slot jobs keep no history), or
    a run job with at least 3 recorded runs whose median wall time is under QUICK_WALL_S."""
    if job.get("kind") == "slot":
        return job.get("tool") == "cargo"
    rows = history.recent(hkey(job))
    return len(rows) >= 3 and median(r["wall_seconds"] for r in rows) < QUICK_WALL_S
