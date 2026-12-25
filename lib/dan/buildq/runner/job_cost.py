from __future__ import annotations

from typing import TYPE_CHECKING

from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.median import median

if TYPE_CHECKING:
    from dan.buildq.runner.history import History
    from dan.model.queue import Config


def job_cost(job: dict, cfg: Config, history: History) -> float:
    if job.get("kind") == "slot":
        return cfg.slot_cost
    rows = history.recent(hkey(job))
    if not rows:
        return 4 if job["class"] in ("full", "land") else 1
    ratio = median(r["cpu_seconds"] / max(r["wall_seconds"], 1) for r in rows)
    return max(1, min(cfg.budget, ratio))
