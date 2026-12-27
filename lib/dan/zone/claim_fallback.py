"""Mark a queued job running outside the runner (a fallback run) so the runner leaves it alone."""
import json

from dan.model.errors import LockStall
from dan.model.pid_started import pid_started
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs

_CLAIMS = ".fallback-claims"


def _same_tree(q, ticket, *, ports):
    """Tickets of the other queued or running jobs in the job's worktree, scanned outside Q/.lock; a queued one may
    start before the lock. A job another fallback claims after the scan is seen through Q/.fallback-claims. One
    submitted after the scan and started by the runner before the lock is not: the mirror of the runner's own window
    (it judges tree_busy from a snapshot outside the lock), open while a fallback claim
    runs, also when the runner is slow and only looks stale."""
    job = read_job(q, ticket, ports=ports)
    if job is None:
        return []
    return [j["ticket"] for j in read_jobs(q, ports=ports)
            if j["ticket"] != ticket and j["state"] in ("queued", "running") and j["worktree"] == job["worktree"]]


def _claimed(q, *, ports):
    try:
        return json.loads(ports.files.read_text(q / _CLAIMS))
    except (OSError, ValueError):
        return []


def _record_claims(q, tickets, *, ports):
    ports.files.write_atomic(q / _CLAIMS, json.dumps(tickets))


def _live_running(q, tickets, *, ports):
    jobs = (read_job(q, t, ports=ports) for t in tickets)
    return [j for j in jobs if j and j["state"] == "running"
            and (j.get("pid") is None or ports.proc.pid_alive(j["pid"], started=pid_started(j)))]


def claim_fallback(q, ticket, why, record, *, ports):
    """Mark the job running outside the runner (fallback: true; pid: this process's, which run_here replaces with
    its run's child's pid once it starts it; the record's mtime before the run) so the runner leaves it alone, but
    only while it is still queued and no live running job it sees (its scan and Q/.fallback-claims) holds its
    worktree and port (tree_busy; a running job with no pid counts as live). True: claimed, the test runs in the
    fallback (run_here), also when the job file is gone or the claim fails on any error. When Q/.lock could not be
    taken it writes a lock-wait fault line and the job stays queued until the run settles it. False: not claimed; the
    runner started it first, and that run is the job's. None: the tree is busy, so the job stays queued. A claim
    rewrites Q/.fallback-claims to the claims still live plus its own, so the file stays small."""
    try:
        candidates = _same_tree(q, ticket, ports=ports)
        with ports.rules.queue_lock(ports, q):
            job = read_job(q, ticket, ports=ports)
            if job is None:
                return True
            if job["state"] != "queued":
                return False
            claims = _claimed(q, ports=ports)
            live = _live_running(q, {*candidates, *claims}, ports=ports)
            if ports.rules.tree_busy(live, job):
                return None
            now = ports.clock.now()
            job.update(state="running", fallback=True, reason=f"fallback: {why}", pid=ports.pid,
                       pid_stamp=now, started=now, record_mtime=ports.files.info(record).mtime if ports.files.exists(record) else None)
            ports.rules.store_job(ports, q, job["ticket"], job)
            _record_claims(q, [*(j["ticket"] for j in live if j["ticket"] in claims), ticket], ports=ports)
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"claim job {ticket} for a fallback run",
                                    outcome="the job stays queued and the test runs here")
    except Exception:
        pass
    return True
