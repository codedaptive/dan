"""Whether the build queue may start a queued job in this decision: the holds a class head and the team guarantee both
obey (Bob's ruling 2026-11-17, creator #4639; D555).

A job starts only when the swap guard does not hold its class, it has a cost (a job submitted since this decision
priced the queue waits for the next one), its worktree is not still being warmed, and no running job holds its
worktree and port. One run at a time per worktree and port (codeteam_tree_busy says why), a port of '*' holding the
whole tree: a queued job waits while a job for the same worktree and port runs, a job on '*' waits for every running
job in its tree, and while it runs no job in its tree starts; jobs in other worktrees, or on another port with no
'*', go ahead.
"""
from collections.abc import Callable

from codeteam_tree_busy import tree_busy


def startable(job: dict, jobs: list[dict], hold: Callable[[str], str | None],
              warm: Callable[[object], bool], port: Callable[[dict], str | None]) -> bool:
    """True when job may start: jobs the queue's whole job list (its running jobs hold
    their worktree and port), hold the swap guard's reason for holding a class (None when it does not),
    warm whether a warm lock is held, port a job's port, '*' or None."""
    return (hold(job["class"]) is None and job.get("cost") is not None and not warm(job.get("warm_lock"))
            and not tree_busy(jobs, job, port))
