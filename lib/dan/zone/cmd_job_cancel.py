"""zone-tool job cancel: take queued jobs out of the queue."""
from pathlib import Path

from dan.zone.read_jobs import read_jobs
from dan.zone.update_job import update_job


def cmd_job_cancel(args, *, ports):
    """zone-tool job cancel <ticket>... | --worktree [PATH]: take queued jobs out of the queue (a running one is left
    to finish). --worktree: every queued job of this worktree (or PATH). Each cancelled job is marked broken,
    reason "cancelled", with exit "unknown" and exit_reason "cancelled", so a `job wait` on it returns 3. Bob,
    2026-11-04: a lane that queued a batch by mistake had no way to withdraw it."""
    q = ports.queue
    if args[:1] == ["--worktree"]:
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
        print(f"{t}: {'cancelled' if done else 'not queued (running, finished or unknown); left as it is'}")
    return 0
