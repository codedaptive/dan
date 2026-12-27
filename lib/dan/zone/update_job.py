"""Change a job under Q/.lock; with `when`, only while it is still in that state."""
from dan.model.errors import LockStall
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.read_job import read_job


class _Stalled:
    def __bool__(self):
        return False

    def __repr__(self):
        return "STALLED"


STALLED = _Stalled()


def update_job(q, ticket, when=None, *, unclaimed=False, if_stopped=None, ports, **changes):
    try:
        with ports.rules.queue_lock(ports, q, ticket):
            job = read_job(q, ticket, ports=ports)
            if job is None or (when and job["state"] != when):
                return None
            if unclaimed and ports.files.exists(job_claim_marker(q, ticket)):
                return None
            if if_stopped is not None and job.get("stopped") is not None:
                changes = {"state": "broken", "reason": job.get("reason"), "finished": changes["finished"], **if_stopped}
            job.update(changes)
            ports.rules.store_job(ports, q, job["ticket"], job)
            return job
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"update job {ticket}",
                                    job=read_job(q, ticket, ports=ports),
                                    outcome="the job is left as it was")
        return STALLED
