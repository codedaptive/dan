"""Mark a queued job running outside the runner (a fallback run) so the runner leaves it alone."""
import json
import os
import time

from codeteam_job_port import job_port
from codeteam_pid_alive import pid_alive
from codeteam_tree_busy import tree_busy
from zone_tool.queue_lock import queue_lock
from zone_tool.read_job import read_job
from zone_tool.read_jobs import read_jobs
from zone_tool.write_job import write_job

# The tickets of zone-tool's fallback claims, read and written only under Q/.lock. No .json suffix: the pathlib readers
# (codeteam-slot, buildq's watchdog) glob Q/*.json, which matches dot-names too.
_CLAIMS = ".fallback-claims"


def _same_tree(q, ticket):
    """Tickets of the other queued or running jobs in the job's worktree, scanned outside Q/.lock; a queued one may
    start before the lock. A job another fallback claims after the scan is seen through Q/.fallback-claims. One
    submitted after the scan and started by the runner before the lock is not: the mirror of the runner's own window
    (it judges tree_busy from a snapshot outside the lock), open while a fallback claim
    runs, also when the runner is slow and only looks stale."""
    job = read_job(q, ticket)
    if job is None:
        return []
    return [j["ticket"] for j in read_jobs(q)
            if j["ticket"] != ticket and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]]


def _claimed(q):
    try:
        return json.loads((q / _CLAIMS).read_text())
    except (OSError, ValueError):
        return []


def _record_claims(q, tickets):
    tmp = q / f"{_CLAIMS}.tmp"
    tmp.write_text(json.dumps(tickets))
    os.replace(tmp, q / _CLAIMS)


def _live_running(q, tickets):
    jobs = (read_job(q, t) for t in tickets)
    return [j for j in jobs if j and j["state"] == "running" and (j.get("pid") is None or pid_alive(j["pid"]))]


def claim_fallback(q, ticket, why, record):
    """Mark the job running outside the runner (fallback: true; pid: this process's, which run_here replaces with
    its run's child's pid once it starts it; the record's mtime before the run) so the runner leaves it alone, but
    only while it is still queued and no live running job it sees (its scan and Q/.fallback-claims) holds its
    worktree and port (tree_busy; a running job with no pid counts as live). True: claimed, the test runs in the
    fallback (run_here), also when the queue cannot be reached. False: the runner started it first, and that run is
    the job's. None: the tree is busy, so the job stays queued. A claim rewrites Q/.fallback-claims to the claims
    still live plus its own, so the file stays small."""
    try:
        candidates = _same_tree(q, ticket)
        with queue_lock(q):
            job = read_job(q, ticket)
            if job is None:
                return True
            if job["state"] != "queued":
                return False
            claims = _claimed(q)
            live = _live_running(q, {*candidates, *claims})
            if tree_busy(live, job, job_port):
                return None
            job.update(state="running", fallback=True, reason=f"fallback: {why}", pid=os.getpid(),
                       started=time.time(), record_mtime=os.path.getmtime(record) if os.path.exists(record) else None)
            write_job(q, job)
            _record_claims(q, [*(j["ticket"] for j in live if j["ticket"] in claims), ticket])
    except Exception:
        pass
    return True
