"""pid_started: the time a job's pid is known to have started by, for pid_alive's `started` check."""
from __future__ import annotations

RUN_STAMP_SLACK = 1


def pid_started(job: dict) -> float | None:
    if job.get("kind") == "slot":
        return _number(job.get("submitted"))
    if job.get("fallback"):
        return _number(job.get("pid_stamp"))
    started = _number(job.get("started"))
    return None if started is None else started + RUN_STAMP_SLACK


def _number(stamp: object) -> float | None:
    return stamp if isinstance(stamp, (int, float)) and not isinstance(stamp, bool) else None
