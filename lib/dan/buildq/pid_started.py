"""pid_started: the time a job's pid is known to have started by, for pid_alive's `started` check."""
from __future__ import annotations

# A runner older than the post-spawn stamp wrote a run job's `started` just before Popen, so its child can start up
# to a moment after the stamp; one second of slack keeps that child alive rather than read as a reused pid.
RUN_STAMP_SLACK = 1


def pid_started(job: dict) -> float | None:
    """A slot job's pid is the codeteam-slot submitter, which runs before it writes the job: its `submitted`. A run
    job's pid is the runner's child, stamped `started` after its spawn: that plus RUN_STAMP_SLACK. None for a
    fallback run job (zone-tool's child starts after the client marks the job, so no stamp follows its fork), and
    when the stamp it would use is missing or not a number (a bool is not one), so a hand-edited job never makes it
    raise; pid_alive then checks the pid alone."""
    if job.get("kind") == "slot":
        return _number(job.get("submitted"))
    if job.get("fallback"):
        return None
    started = _number(job.get("started"))
    return None if started is None else started + RUN_STAMP_SLACK


def _number(stamp: object) -> float | None:
    return stamp if isinstance(stamp, (int, float)) and not isinstance(stamp, bool) else None
