"""Team and port sharing rules for jobs that use the same checkout."""
from __future__ import annotations
from collections.abc import Callable

from dan.model.worktree_team import worktree_team


def job_team(job: dict) -> str | None:
    """job["team"] when it is a non-empty string, else the worktree's first "team-" folder, else None."""
    team = job.get("team")
    if isinstance(team, str) and team:
        return team
    return worktree_team(job.get("worktree"))


_WHOLE_TREE = "*"


def _same_port(a: str | None, b: str | None) -> bool:
    if a == b or _WHOLE_TREE in (a, b):
        return True
    if a is None or b is None:
        return False
    name_a, _, root_a = a.partition(" ")
    name_b, _, root_b = b.partition(" ")
    return name_a == name_b == "swift" and (not root_a or not root_b or root_a == root_b)


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job shares job's worktree and has a matching port: equal (including None),
    either port is '*', or both are swift and their roots match or either root is absent."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and _same_port(port(other), port(job)) for other in jobs)


def startable(job: dict, jobs: list[dict], hold: Callable[[str], str | None],
              warm: Callable[[object], bool], port: Callable[[dict], str | None]) -> bool:
    """True when job may start: jobs the queue's whole job list (its running jobs hold
    their worktree and port), hold the swap guard's reason for holding a class (None when it does not),
    warm whether a warm lock is held, port a job's port, '*' or None."""
    return (hold(job["class"]) is None and job.get("cost") is not None and not warm(job.get("warm_lock"))
            and not tree_busy(jobs, job, port))
