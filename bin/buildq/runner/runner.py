from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from buildq.runner.guard import Guard
from buildq.runner.history import History
from buildq.runner.load_config import load_config
from buildq.runner.queue import Queue
from buildq.runner.read_swap import read_swap
from buildq.runner.runner_hang import RunnerHang
from buildq.runner.runner_heartbeat import RunnerHeartbeat
from buildq.runner.runner_hold_log import RunnerHoldLog
from buildq.runner.runner_reconcile import RunnerReconcile
from buildq.runner.runner_start import RunnerStart
from buildq.runner.well_formed import well_formed

if TYPE_CHECKING:
    import subprocess
    from collections.abc import Callable

    import codeteam_hang


class Runner(RunnerReconcile, RunnerHang, RunnerStart, RunnerHoldLog, RunnerHeartbeat):
    def __init__(self, q: Path, conf: Path):
        self.q = q
        self.queue = Queue(q)
        self.conf = conf
        self.history = History(q.parent / "queue-history.jsonl")
        self.children: dict[str, subprocess.Popen] = {}
        self.jobs: dict[str, dict] = {}
        self.watches: dict[str, codeteam_hang.HangWatch] = {}
        self.log_sizes: dict[str, int] = {}
        self.holds: dict[str, tuple] = {}
        self.trimmed_at: float | None = None
        self.waiting: Callable[[], None] | None = None
        self.finished = True

    def tick(self) -> bool:
        """One decision: prune, settle, start (then log why each job still queued waits), forecast, heartbeat. True
        while any job is queued or running. Q is listed and read once, into `self.jobs`; every write below updates
        that snapshot in place, so a decision costs one read of each job file however many phases it has. A job
        submitted meanwhile waits one tick.
        While a write waits for Q/.lock, the heartbeat is rewritten from the snapshot every CODETEAM_BUILDQ_TICK
        seconds, so a tick slowed by that wait is not read as a dead runner. A tick that raises writes no end-of-tick
        heartbeat, and the tick after it writes no wait beat, so a runner whose ticks keep raising goes stale."""
        armed, self.finished = self.finished, False
        cfg = load_config(self.conf)
        guard = Guard(read_swap(), cfg.swap_max)
        self.waiting = (lambda: self.write_heartbeat(cfg, guard, list(self.jobs.values()))) if armed else None
        self.history = History(self.q.parent / "queue-history.jsonl")
        self.jobs = {job["ticket"]: job for job in self.queue.all()}
        self.prune(cfg)
        self.reconcile()
        self.price_queued(cfg)
        self.start_jobs(cfg, guard)
        self.refresh_queued(cfg, guard)
        jobs = list(self.jobs.values())
        self.write_heartbeat(cfg, guard, jobs)
        self.finished = True
        return any(j.get("state") in ("queued", "running") for j in jobs)

    def write(self, ticket: str, change: dict, expect: str | None = None) -> dict | None:
        """One locked write of a job file, then the snapshot follows it. When the write finds the job gone or no
        longer in `expect` (a submitter changed it), the file is read again and the snapshot takes what is there, or
        forgets the ticket, so the loop that asked never sees the stale entry again. While the write waits for Q/.lock,
        `self.waiting` (set by tick; None before the first tick and in the tick after a raised one) rewrites the
        heartbeat. The written job, or None."""
        written = self.queue.update(ticket, change, expect, waiting=self.waiting)
        current = written or self.queue.read(ticket)
        if well_formed(current, ticket):
            self.jobs[ticket] = current
        else:
            self.jobs.pop(ticket, None)
        return written
