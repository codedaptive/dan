"""Mark a queued job running here so the runner leaves it alone."""
import os
import time

from codeteam_job_port import job_port
from codeteam_tree_busy import tree_busy
from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.read_jobs import read_jobs
from zone_tool.write_job import write_job


def claim_fallback(q, ticket, why, record):
    """Mark the job running here (fallback: true, this process's pid, the record's mtime before the run) so the
    runner leaves it alone, but only while it is still queued and no live running job holds its worktree and port
    (tree_busy). True: claimed, the test runs here, also when the queue cannot be reached. False: the runner
    started it first, and that run is the job's. None: the tree is busy, so the job stays queued."""
    try:
        with queue_lock(q):
            job = read_job(q, ticket)
            if job is None:
                return True
            if job["state"] != "queued":
                return False
            running = [j for j in read_jobs(q) if j["state"] == "running" and _alive(j.get("pid"))]
            if tree_busy(running, job, job_port):
                return None
            job.update(state="running", fallback=True, reason=f"fallback: {why}", pid=os.getpid(),
                       started=time.time(), record_mtime=os.path.getmtime(record) if os.path.exists(record) else None)
            write_job(q, job)
    except Exception:
        pass
    return True


def _alive(pid):
    """A job with no pid counts as alive: nothing says its run has gone. PermissionError means the process exists
    under another user."""
    if pid is None:
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True
