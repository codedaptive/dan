"""Team and port sharing rules for jobs that use the same checkout."""
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path


def job_team(job: dict) -> str | None:
    """job["team"] when it is a non-empty string, else the worktree's first "team-" folder, else None."""
    team = job.get("team")
    if isinstance(team, str) and team:
        return team
    return worktree_team(job.get("worktree"))


def worktree_team(worktree):
    return next((part for part in Path(worktree or "").parts if part.startswith("team-")), None)


_WHOLE_TREE = "*"


def _same_port(a: str | None, b: str | None) -> bool:
    return a == b or _WHOLE_TREE in (a, b)


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job in jobs (the whole queue will do) has job's worktree and the same port: port(other)
    == port(job), None included, or either port is '*'."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and _same_port(port(other), port(job)) for other in jobs)


def startable(job: dict, jobs: list[dict], hold: Callable[[str], str | None],
              warm: Callable[[object], bool], port: Callable[[dict], str | None]) -> bool:
    """True when job may start: jobs the queue's whole job list (its running jobs hold
    their worktree and port), hold the swap guard's reason for holding a class (None when it does not),
    warm whether a warm lock is held, port a job's port, '*' or None."""
    return (hold(job["class"]) is None and job.get("cost") is not None and not warm(job.get("warm_lock"))
            and not tree_busy(jobs, job, port))
