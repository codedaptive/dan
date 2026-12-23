from __future__ import annotations

from dan.buildq.runner.constants import QUICK_WALL_S
from dan.buildq.runner.history import History
from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.median import median


def is_quick(job: dict, history: History) -> bool:
    """Whether a job takes seconds and may start in the quick lane: a run job with at least 3 recorded runs whose
    median wall time is under QUICK_WALL_S. Slot jobs keep no history, so none is quick."""
    if job.get("kind") == "slot":
        return False
    rows = history.recent(hkey(job))
    return len(rows) >= 3 and median(r["wall_seconds"] for r in rows) < QUICK_WALL_S
