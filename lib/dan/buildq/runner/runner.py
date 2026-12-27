from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.queue import Queue
from dan.buildq.runner.bad_fields import bad_fields
from dan.buildq.runner.check_fields import check_fields
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.history import History
from dan.buildq.runner.jin_lanes import JinLanes
from dan.buildq.runner.table_config import table_config
from dan.buildq.runner.queue_toml import queue_toml
from dan.buildq.runner.read_swap import read_swap
from dan.buildq.runner.runner_hang import RunnerHang
from dan.buildq.runner.runner_heartbeat import RunnerHeartbeat
from dan.buildq.runner.runner_hold_log import RunnerHoldLog
from dan.buildq.runner.runner_job_raise import RunnerJobRaise
from dan.buildq.runner.runner_reconcile import RunnerReconcile
from dan.buildq.runner.runner_stall import RunnerStall
from dan.buildq.runner.runner_start import RunnerStart
from dan.buildq.runner.slot_limits import SlotLimits
from dan.buildq.well_formed import well_formed
from dan.model.errors import LockStall

if TYPE_CHECKING:
    from collections.abc import Callable

    from dan.buildq.dependencies import Ports


class Runner(RunnerReconcile, RunnerHang, RunnerStart, RunnerHoldLog, RunnerHeartbeat, RunnerJobRaise,
             RunnerStall):
    def __init__(self, ports: Ports, q: Path, conf: Path):
        self.ports = ports
        self.q = q
        self.queue = Queue(ports, q)
        self.conf = conf
        self.jin_lanes = JinLanes()
        self.slot_limits = SlotLimits()
        self.slot_faults: set[str] = set()
        self.history = History(ports.files, q.parent / "queue-history.jsonl")
        self.children: dict[str, int] = {}
        self.adopted: dict[str, dict] = {}
        self.exits: dict[str, int] = {}
        self.jobs: dict[str, dict] = {}
        self.watches: dict[str, object] = {}
        self.hang_settings: dict[str, tuple[float, float]] = {}
        self.log_sizes: dict[str, int] = {}
        self.stops: dict[str, float] = {}
        self.holds: dict[str, tuple] = {}
        self.trimmed_at: float | None = None
        self.waiting: Callable[[], None] | None = None
        self.finished = True
        self.stall: LockStall | None = None
        self.raised: set[str] = set()
        self.claimed: set[str] = set()
        self.listed_claims: set[str] = set()
        self.raise_counts: dict[str, int] = {}

    def tick(self) -> bool:
        """One decision: prune, settle, start (then log why each job still queued waits), forecast, heartbeat. True
        while any job is queued or running, or a child it started or adopted is alive (a settled job's included). Q is
        listed and read once, into `self.jobs`; every write below updates that snapshot in place, so a decision costs one read
        of each job file however many phases it has. A job submitted meanwhile waits one tick.
        While a write waits for Q/.lock, the heartbeat is rewritten from the snapshot every CODETEAM_BUILDQ_TICK
        seconds, so a tick slowed by that wait is not read as a dead runner. A tick that raises writes no end-of-tick
        heartbeat, and the tick after it writes no wait beat, so a runner whose ticks keep raising goes stale.
        A write that gives up waiting for Q/.lock, or cannot take it at all, raises LockStall out of the tick, so a
        runner whose Q/.lock is never let go goes stale too; the first tick that gets Q/.lock settles the job that
        write was for (settle_stall), after each job's field check and before prune, reconcile, price and start. A
        raise in one job's work is tied to that job (RunnerJobRaise.guarded), and the others go on. Each job's fields
        are checked first (_check_fields, through guarded): a job whose cost, started or finished is not a number, or
        whose team or worktree is not a string, sits out every per-job phase of the decision, and its snapshot entry
        becomes a copy with those fields None, so the shared code that reads the whole queue (the tree and team
        holds, class pick, the heartbeat's cost sum, team counts) reads only good values and still counts the job.
        Its job file is left as it is until it settles."""
        armed, self.finished = self.finished, False
        data = queue_toml(self.ports, self.conf)
        cfg = table_config(self.ports, data)
        self.slot_limits = SlotLimits.from_table(data)
        self.jin_lanes = JinLanes.from_table(data)
        guard = Guard(read_swap(self.ports), cfg.swap_max)
        self.waiting = (lambda: self.write_heartbeat(cfg, guard, list(self.jobs.values()))) if armed else None
        self.history = History(self.ports.files, self.q.parent / "queue-history.jsonl")
        self.jobs = {job["ticket"]: job for job in self.queue.all()}
        self.listed_claims = set(self.queue.claims)
        self.new_decision()
        for job in list(self.jobs.values()):
            self.guarded(job, self._check_fields)
        if self.stall is not None:
            self.settle_stall()
        self.prune(cfg)
        self.reconcile()
        self.price_queued(cfg)
        self.start_jobs(cfg, guard)
        self.refresh_queued(cfg, guard)
        jobs = list(self.jobs.values())
        self.write_heartbeat(cfg, guard, jobs)
        self.finished = True
        return any(j.get("state") in ("queued", "running") for j in jobs) or self.child_alive()

    def _check_fields(self, job: dict) -> None:
        """check_fields(job), after the snapshot's entry for a job with bad fields becomes a copy with them None. A
        team that is not a string is unreadable: that job starts nothing this decision; while it runs it counts for
        the team its worktree names, or for none."""
        if bad := bad_fields(job):
            self.jobs[job["ticket"]] = job | dict.fromkeys(bad)
        check_fields(job)

    def write(self, ticket: str, change: dict, expect: str | None = None) -> dict | None:
        """One locked write of a job file, then the snapshot follows it. When the write finds the job gone or no
        longer in `expect` (a submitter changed it), the file is read again and the snapshot takes what is there, or
        forgets the ticket, so the loop that asked never sees the stale entry again. While the write waits for Q/.lock,
        `self.waiting` (set by tick; None before the first tick and in the tick after a raised one) rewrites the
        heartbeat. The written job, or None. A write that cannot take Q/.lock raises LockStall, which the runner keeps
        in `self.stall` for the next tick to settle."""
        try:
            written = self.queue.update(ticket, change, expect, waiting=self.waiting)
        except LockStall as stall:
            self.stall = stall
            raise
        current = written or self.queue.read(ticket)
        if well_formed(current, ticket):
            self.jobs[ticket] = current
        else:
            self.jobs.pop(ticket, None)
        return written
