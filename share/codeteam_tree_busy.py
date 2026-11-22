"""Whether a running job already holds a job's worktree and port, so the job must wait its turn.

One run per worktree and port. A locked xcodebuild database (2026-11-04: GeniusLocusKit's 16 Swift groups started
together in one worktree) is why builds take turns per worktree and port. A job with no port counts as its own port,
None: a codeteam job has no Cargo.toml or Package.swift, so job_port gives it no port and, if
None never matched, two tests/validation jobs would run side by side in one tree (validation#26). Imports only the
standard library, as the other share/ modules zone_tool imports do (it has only share/ on sys.path).
"""
from collections.abc import Callable


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job in jobs (the whole queue will do) has job's worktree and the same port: port(other)
    == port(job), None included."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and port(other) == port(job) for other in jobs)
