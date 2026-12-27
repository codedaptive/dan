import signal
from pathlib import Path

from dan.model.errors import LockStall, ProcessError
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.job_is_fallback_claim import job_is_fallback_claim
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs
from dan.zone.update_job import STALLED, update_job


def cmd_job_cancel(args, *, ports):
    q = ports.queue
    by_worktree = args[:1] == ["--worktree"]
    if by_worktree:
        wt = str(ports.files.resolve(ports.cwd / args[1])) if len(args) > 1 else str(Path(ports.git.root(str(ports.cwd))))
        tickets = [j["ticket"] for j in read_jobs(q, ports=ports) if j["state"] == "queued" and j.get("worktree") == wt]
    else:
        tickets = args
    if not tickets:
        print("nothing queued to cancel")
        return 0
    stalled = False
    for t in tickets:
        outcome = _cancel(q, t, by_worktree, ports)
        print(f"{t}: {outcome}")
        stalled = stalled or outcome == _NOT_RECORDED
    return COULD_NOT_RUN if stalled else 0


_NOT_QUEUED = "not queued (running, finished or unknown); left as it is"
_NOT_HERE = "not queued or running (finished or unknown); left as it is"
_NOT_RECORDED = "the cancel could not be recorded (the queue lock could not be taken); left as it is"


def _cancelled_fields(ports):
    return {"state": "broken", "reason": "cancelled", "exit": "unknown",
            "exit_reason": "cancelled", "finished": ports.clock.now(), "stopped": ports.clock.monotonic()}


def _cancel(q, t, by_worktree, ports):
    done = update_job(q, t, when="queued", unclaimed=True, ports=ports, **_cancelled_fields(ports))
    if done is STALLED:
        return _NOT_RECORDED
    if done:
        return "cancelled"
    return _stop_running(q, t, ports, queued_only=by_worktree)


def _stop_running(q, t, ports, *, queued_only):
    try:
        with ports.rules.queue_lock(ports, q, t):
            job = read_job(q, t, ports=ports)
            state = job["state"] if job is not None else None
            if queued_only and state != "queued":
                return _NOT_QUEUED
            if state not in ("queued", "running"):
                return _NOT_HERE
            if job.get("kind") != "run":
                return f"a running {job.get('kind')} job cannot be stopped by job cancel; left as it is"
            if state == "queued":
                job.update(_cancelled_fields(ports))
                ports.rules.store_job(ports, q, t, job)
                return "cancelled (it held a claim; a run here, if one started, stops itself)"
            if job.get("stopped") is not None:
                return "already stopping; left as it is"
            fallback = job_is_fallback_claim(q, job, ports=ports)
            job.update(stopped=ports.clock.monotonic(), reason="cancelled")
            ports.rules.store_job(ports, q, t, job)
    except LockStall as e:
        ports.rules.lock_wait_fault(ports, e, tool="zone-tool", purpose=f"update job {t}",
                                    job=read_job(q, t, ports=ports), outcome="the job is left as it was")
        return _NOT_RECORDED
    if fallback:
        return "stopping (stop written, no signal sent; the fallback run settles it)"
    return _signal_runner(job, ports)


def _signal_runner(job, ports):
    pid = job.get("pid")
    try:
        if type(pid) is int and pid > 0 and ports.job_pid_alive is not None and ports.job_pid_alive(job):
            ports.proc.kill_tree(pid, signal.SIGTERM)
            return "stopping (SIGTERM sent; the runner settles it)"
    except ProcessError:
        pass
    return "stopping (stop written, no signal sent; the runner settles it)"
