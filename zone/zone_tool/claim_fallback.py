"""Mark a queued job running here so the runner leaves it alone."""
import os
import time

from codeteam_job_port import job_port
from codeteam_pid_alive import pid_alive
from codeteam_tree_busy import tree_busy
from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.read_jobs import read_jobs
from zone_tool.write_job import write_job


def _same_tree(q, ticket):
    """Tickets of the other queued or running jobs in the job's worktree, scanned outside Q/.lock. Queued ones count
    too: one the runner starts between this scan and the lock is then still re-read under it."""
    job = read_job(q, ticket)
    if job is None:
        return []
    return [j["ticket"] for j in read_jobs(q)
            if j["ticket"] != ticket and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]]


def _live_running(q, tickets):
    jobs = (read_job(q, t) for t in tickets)
    return [j for j in jobs if j and j["state"] == "running" and (j.get("pid") is None or pid_alive(j["pid"]))]


def claim_fallback(q, ticket, why, record):
    """Mark the job running here (fallback: true, this process's pid, the record's mtime before the run) so the
    runner leaves it alone, but only while it is still queued and no live running job holds its worktree and port
    (tree_busy; a running job with no pid counts as live). True: claimed, the test runs here, also when the queue
    cannot be reached. False: the runner started it first, and that run is the job's. None: the tree is busy, so the
    job stays queued."""
    try:
        candidates = _same_tree(q, ticket)
        with queue_lock(q):
            job = read_job(q, ticket)
            if job is None:
                return True
            if job["state"] != "queued":
                return False
            if tree_busy(_live_running(q, candidates), job, job_port):
                return None
            job.update(state="running", fallback=True, reason=f"fallback: {why}", pid=os.getpid(),
                       started=time.time(), record_mtime=os.path.getmtime(record) if os.path.exists(record) else None)
            write_job(q, job)
    except Exception:
        pass
    return True
