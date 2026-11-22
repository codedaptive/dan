"""Whether a running job already holds a job's worktree and port, so the job must wait its turn.

One run per worktree and port. A locked xcodebuild database (2026-11-04: GeniusLocusKit's 16 Swift groups started
together in one worktree) is why builds take turns per worktree and port. A job with no port counts as its own port,
None: every codeteam job is port-less, so without that two tests/validation jobs ran side by side in one tree
(validation#26). Imports only the standard library, so zone_tool can load it with only share/ on sys.path.
"""
from collections.abc import Callable


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job in jobs (the whole queue will do) has job's worktree and port(it) == port(job)."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and port(other) == port(job) for other in jobs)
