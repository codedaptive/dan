"""Whether a running job already holds a job's worktree and port, so the job must wait its turn.

One run per worktree and port. A locked xcodebuild database (2026-11-04: GeniusLocusKit's 16 Swift groups started
together in one worktree) is why builds take turns per worktree and port. A port of '*' holds the whole tree: it
matches every running job in that worktree, on either side. None is a port like any other, so two jobs with no port
take turns in one tree (validation#26). Which port a job has is each caller's port function's decision (the build
queue's lives in bin/buildq, which zone_tool cannot import), so each caller passes its own. Imports only the
standard library, so zone_tool can load it with share/ on sys.path.
"""
from collections.abc import Callable

_WHOLE_TREE = "*"


def _same_port(a: str | None, b: str | None) -> bool:
    return a == b or _WHOLE_TREE in (a, b)


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job in jobs (the whole queue will do) has job's worktree and the same port: port(other)
    == port(job), None included, or either port is '*'."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and _same_port(port(other), port(job)) for other in jobs)
