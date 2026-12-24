import contextlib

from dan.zone.update_job import update_job


def record_running_pid(q, ticket, pid, *, ports) -> None:
    with contextlib.suppress(OSError):
        update_job(q, ticket, when="running", pid=pid, pid_stamp=ports.clock.now(), ports=ports)
