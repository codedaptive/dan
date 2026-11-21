"""Change a job under Q/.lock; with `when`, only while it is still in that state."""
from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.write_job import write_job


def update_job(q, ticket, when=None, **changes):
    """Change a job under Q/.lock; with `when`, only while it is still in that state. The job, or None."""
    with queue_lock(q):
        job = read_job(q, ticket)
        if job is None or (when and job["state"] != when):
            return None
        job.update(changes)
        write_job(q, job)
        return job
