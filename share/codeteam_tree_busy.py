"""Whether a running job already holds a job's worktree and port, so the job must wait its turn.

One run per worktree and port. A locked xcodebuild database (2026-11-04: GeniusLocusKit's 16 Swift groups started
together in one worktree) is why builds take turns per worktree and port. A job with no port counts as its own port,
None: a job the caller's port function gives no port (a slot job, or a zone test in no Cargo or Swift package at
or above its folder) counts as port None, and if None never matched, two such jobs would run side by side in one tree
(validation#26). Which port a job has is the caller's decision (the build queue's job_port lives in bin/buildq, which
zone_tool cannot import), so each caller passes its own. Imports only the standard library, so zone_tool can load it
with share/ on sys.path.
"""
from collections.abc import Callable


def tree_busy(jobs: list[dict], job: dict, port: Callable[[dict], str | None]) -> bool:
    """True when a running job in jobs (the whole queue will do) has job's worktree and the same port: port(other)
    == port(job), None included."""
    return any(other.get("state") == "running" and other.get("worktree") == job.get("worktree")
               and port(other) == port(job) for other in jobs)
