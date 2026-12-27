"""Mark a queued job running outside the runner (a fallback run) so the runner leaves it alone."""
import json

from dan.model.errors import LockStall
from dan.model.job_claim import JobClaim
from dan.model.pid_started import pid_started
from dan.zone.job_claim_fault import job_claim_fault
from dan.zone.job_claim_marker import job_claim_marker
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


def _claim_job(q, ticket, why, record, candidates, *, ports):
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
    reason = f"fallback: {why}" if job.get("stopped") is None else job.get("reason")
    job.update(state="running", fallback=True, reason=reason, pid=ports.pid,
               pid_stamp=now, started=now, record_mtime=ports.files.info(record).mtime if ports.files.exists(record) else None)
    ports.rules.store_job(ports, q, job["ticket"], job)
    _record_claims(q, [*(j["ticket"] for j in live if j["ticket"] in claims), ticket], ports=ports)
    return True


def claim_fallback(q, ticket, why, record, *, ports):
    marker = job_claim_marker(q, ticket)
    try:
        created = ports.files.create_exclusive(marker, JobClaim(ports.pid, ports.host, ports.clock.now()).format())
    except OSError as e:
        created = False
        job_claim_fault(marker, e, read_job(q, ticket, ports=ports), ports=ports)
    else:
        if not created:
            return False
    claimed = True
    try:
        candidates = _same_tree(q, ticket, ports=ports)
        with ports.rules.queue_lock(ports, q, ticket):
            claimed = _claim_job(q, ticket, why, record, candidates, ports=ports)
            if created and not claimed:
                ports.files.remove(marker, missing_ok=True)
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"claim job {ticket} for a fallback run",
                                    job=read_job(q, ticket, ports=ports),
                                    outcome="the job stays queued and the test runs here")
    except Exception:
        pass
    return claimed
