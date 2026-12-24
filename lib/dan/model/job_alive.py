from __future__ import annotations

from collections.abc import Callable

from dan.model.pid_started import pid_started


def job_alive(job: dict, pid_alive: Callable[..., bool]) -> bool:
    pid = job.get("pid")
    started = pid_started(job)
    if type(pid) is not int or started is None:
        return False
    return bool(pid_alive(pid, started=started))
