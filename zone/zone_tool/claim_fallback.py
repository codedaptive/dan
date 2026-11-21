"""Mark a queued job running here so the runner leaves it alone."""
import os
import time

from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.write_job import write_job


def claim_fallback(q, ticket, why, record):
    """Mark the job running here (fallback: true, this process's pid, the record's mtime before the run) so the
    runner leaves it alone, but only while it is still queued. False when the runner started it first: that run
    is the job's. True otherwise, also when the queue cannot be reached: the test then runs here anyway."""
    try:
        with queue_lock(q):
            job = read_job(q, ticket)
            if job is None:
                return True
            if job["state"] != "queued":
                return False
            job.update(state="running", fallback=True, reason=f"fallback: {why}", pid=os.getpid(),
                       started=time.time(), record_mtime=os.path.getmtime(record) if os.path.exists(record) else None)
            write_job(q, job)
    except Exception:
        pass
    return True
