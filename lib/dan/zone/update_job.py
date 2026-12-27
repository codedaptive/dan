"""Change a job under Q/.lock; with `when`, only while it is still in that state."""
from dan.model.errors import LockStall
from dan.zone.read_job import read_job


class _Stalled:
    def __bool__(self):
        return False

    def __repr__(self):
        return "STALLED"


STALLED = _Stalled()


def update_job(q, ticket, when=None, *, ports, **changes):
    """Change a job under Q/.lock; with `when`, only while it is still in that state. The updated job, or a
    falsy answer when nothing was written: None when the job is gone or in another state, STALLED (compare it with
    `is`) when Q/.lock could not be taken, which writes a lock-wait fault line."""
    try:
        with ports.rules.queue_lock(ports, q):
            job = read_job(q, ticket, ports=ports)
            if job is None or (when and job["state"] != when):
                return None
            job.update(changes)
            ports.rules.store_job(ports, q, job["ticket"], job)
            return job
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"update job {ticket}",
                                    outcome="the job is left as it was")
        return STALLED
