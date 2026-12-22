"""zone-tool job cancel: take queued jobs out of the queue, and stop running run jobs."""
import signal
from pathlib import Path

from dan.model.errors import ProcessError
from dan.zone.read_job import read_job
from dan.zone.read_jobs import read_jobs
from dan.zone.update_job import update_job


def cmd_job_cancel(args, *, ports):
    """zone-tool job cancel <ticket>... | --worktree [PATH]: take queued jobs out of the queue. --worktree: every queued
    job of this worktree (or PATH). Each cancelled job is marked broken, reason "cancelled", with exit "unknown" and
    exit_reason "cancelled", so a `job wait` on it returns 3. A running run job named by ticket gets SIGTERM only when
    its pid is alive and started no later than the job's start stamp; the runner kills what is left after its KILL_AFTER
    and settles it broken. A running slot job, or a run job already stopping, is left as it is; --worktree never stops
    a running job."""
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
    for t in tickets:
        done = update_job(q, t, when="queued", state="broken", reason="cancelled", exit="unknown",
                          exit_reason="cancelled", finished=ports.clock.now(), ports=ports)
        print(f"{t}: {'cancelled' if done else _NOT_QUEUED if by_worktree else _stop_running(q, t, ports)}")
    return 0


_NOT_QUEUED = "not queued (running, finished or unknown); left as it is"
_NOT_HERE = "not queued or running (finished or unknown); left as it is"


def _stop_running(q, t, ports):
    job = read_job(q, t, ports=ports)
    if job is None or job["state"] != "running":
        return _NOT_HERE
    if job.get("kind") != "run":
        return f"a running {job.get('kind')} job cannot be stopped by job cancel; left as it is"
    if job.get("stopped") is not None:
        return "already stopping; left as it is"
    job = update_job(q, t, when="running", stopped=ports.clock.monotonic(), reason="cancelled", ports=ports)
    if job is None:
        return _NOT_HERE
    pid = job.get("pid")
    try:
        if type(pid) is int and pid > 0 and ports.job_pid_alive is not None and ports.job_pid_alive(job):
            ports.proc.kill_tree(pid, signal.SIGTERM)
            return "stopping (SIGTERM sent; the runner settles it)"
    except ProcessError:
        pass
    return "stopping (stop written, no signal sent; the runner settles it)"
