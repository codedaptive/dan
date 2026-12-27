import signal
from pathlib import Path

from dan.model.errors import ProcessError
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.job_claim_marker import job_claim_marker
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


def _cancel(q, t, by_worktree, ports):
    done = update_job(q, t, when="queued", unclaimed=True, state="broken", reason="cancelled", exit="unknown",
                      exit_reason="cancelled", finished=ports.clock.now(), ports=ports)
    if done is STALLED:
        return _NOT_RECORDED
    if done:
        return "cancelled"
    return _NOT_QUEUED if by_worktree else _stop_running(q, t, ports)


def _stop_running(q, t, ports):
    job = read_job(q, t, ports=ports)
    if job is None or job["state"] not in ("queued", "running"):
        return _NOT_HERE
    if job.get("kind") != "run":
        return f"a running {job.get('kind')} job cannot be stopped by job cancel; left as it is"
    if job.get("stopped") is not None:
        return "already stopping; left as it is"
    claimed = job["state"] == "queued" or ports.files.exists(job_claim_marker(q, t))
    job = update_job(q, t, when=job["state"], stopped=ports.clock.monotonic(), reason="cancelled", ports=ports)
    if job is STALLED:
        return _NOT_RECORDED
    if job is None:
        return _NOT_HERE
    if claimed or job.get("fallback"):
        return "stopping (stop written, no signal sent; the fallback run settles it)"
    pid = job.get("pid")
    try:
        if type(pid) is int and pid > 0 and ports.job_pid_alive is not None and ports.job_pid_alive(job):
            ports.proc.kill_tree(pid, signal.SIGTERM)
            return "stopping (SIGTERM sent; the runner settles it)"
    except ProcessError:
        pass
    return "stopping (stop written, no signal sent; the runner settles it)"
