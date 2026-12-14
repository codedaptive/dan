from __future__ import annotations

from dan.buildq.runner.bad_fields import bad_fields


def check_fields(job: dict) -> None:
    """Raises TypeError naming the first field bad_fields finds: a job's cost, started or finished that is not a
    number, or its team or worktree that is not a string."""
    if bad := bad_fields(job):
        field, needs = next(iter(bad.items()))
        raise TypeError(f"job field {field!r} is {type(job[field]).__name__} {job[field]!r}, not {needs}")
