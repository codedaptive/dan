"""Why a queued job the start loop left waiting did not start: the first hold that applies, in the order of
share/codeteam_startable.startable, then the shared pool's. The rules stay in share/ (tree_busy, pool_admits); this
asks them which one held the job, with the pool counted as next_job and class_pick count it."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from typing import TYPE_CHECKING

from dan.buildq.runner.pool_jobs import pool_jobs

if TYPE_CHECKING:
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config


def hold_reason(rules, job: dict, jobs: list[dict], heads: dict[str, dict | None], cfg: Config, guard: Guard,
                warm: Callable[[object], bool],
                port: Callable[[dict], str | None]) -> tuple[str, str | None, object] | None:
    """(hold, behind, value) for queued job: hold the kind ("swap", "unpriced", "warm", "tree", "ceiling" or
    "budget"), behind the ticket of the job it waits on (the running job holding its worktree and port, or its class
    head when that is another job), value what the hold was judged on. jobs is the whole queue, heads each class's
    next startable job. None when no earlier hold applies and either the job's class has no head (heads not taken
    from the same snapshot of warm and port, which log_holds never passes) or the pool would admit the class head
    now, as when a warm lock frees between next_job and log_holds: no rule holds the job. Its class head is admitted
    now and starts when the pool next admits it, and a job behind that head waits its turn."""
    if (reason := guard.hold(job["class"])) is not None:
        return reason, None, guard.swap
    if job.get("cost") is None:
        return "unpriced", None, None
    if warm(job.get("warm_lock")):
        return "warm", None, job.get("warm_lock")
    holder = next((o for o in jobs if o.get("state") == "running" and rules.tree_busy([o], job, port)), None)
    if holder is not None:
        return "tree", holder["ticket"], port(job)
    if heads[job["class"]] is None:
        return None
    return _pool_hold(rules.pool_admits, job["class"], job, jobs, heads, cfg)


def _pool_hold(pool_admits, cls: str, job: dict, jobs: list[dict], heads: dict[str, dict | None],
               cfg: Config) -> tuple[str, str | None, object] | None:
    """The shared pool's hold on class cls, as class_pick counts it (no quick job). None when the pool admits the
    head with the real shares. The ceiling is why when the same head would be admitted with that class's ceiling
    lifted; otherwise the budget is."""
    head = heads[cls]
    behind = head["ticket"] if head["ticket"] != job["ticket"] else None
    pool = pool_jobs(jobs)
    count = Counter(j.get("class") for j in pool)
    used = sum(j.get("cost") or 0 for j in pool)
    if pool_admits(cls, heads, count, used, cfg):
        return None
    guaranteed, ceiling = cfg.shares[cls]
    lifted = replace(cfg, shares={**cfg.shares, cls: (guaranteed, 0)})
    if pool_admits(cls, heads, count, used, lifted):
        return "ceiling", behind, {"running": count[cls], "ceiling": ceiling}
    return "budget", behind, {"used": used, "cost": head["cost"], "budget": cfg.budget}
