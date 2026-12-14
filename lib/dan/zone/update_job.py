"""Change a job under Q/.lock; with `when`, only while it is still in that state."""
from dan.zone.read_job import read_job


def update_job(q, ticket, when=None, *, ports, **changes):
    """Change a job under Q/.lock; with `when`, only while it is still in that state. The job, or None."""
    with ports.rules.queue_lock(ports, q):
        job = read_job(q, ticket, ports=ports)
        if job is None or (when and job["state"] != when):
            return None
        job.update(changes)
        ports.rules.store_job(ports, q, job["ticket"], job)
        return job
