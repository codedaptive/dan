import contextlib

from dan.model.job_claim import JobClaim
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.update_job import update_job


def record_running_pid(q, ticket, pid, *, ports) -> None:
    marker = job_claim_marker(q, ticket)
    with contextlib.suppress(OSError):
        if ports.files.exists(marker):
            ports.files.write_atomic(marker, JobClaim(pid, ports.host, ports.clock.now()).format())
    with contextlib.suppress(OSError):
        update_job(q, ticket, when="running", pid=pid, pid_stamp=ports.clock.now(), ports=ports)
