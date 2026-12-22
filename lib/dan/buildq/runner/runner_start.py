from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

from dan.buildq.runner.ccjin_admits import ccjin_admits
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.runner.constants import CLASSES, DEV_CCJIN_SHARE, QUICK_MAX
from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.is_full_prove import is_full_prove
from dan.buildq.runner.is_lane_job import is_lane_job
from dan.buildq.runner.is_quick import is_quick
from dan.buildq.runner.jin_lanes import JinLanes
from dan.buildq.runner.long_lane import long_lane
from dan.buildq.runner.median import median
from dan.buildq.runner.pool_jobs import pool_jobs
from dan.buildq.runner.record_mtime import record_mtime
from dan.buildq.runner.round_robin import round_robin
from dan.buildq.runner.runner_child import RunnerChild
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.warm_held import warm_held

if TYPE_CHECKING:
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config


class RunnerStart(RunnerChild):
    def cost_of(self, job: dict, cfg: Config) -> float:
        if job.get("kind") == "slot":
            return cfg.slot_cost
        rows = self.history.recent(hkey(job))
        if not rows:
            return 4 if job["class"] in ("full", "land") else 1
        ratio = median(r["cpu_seconds"] / max(r["wall_seconds"], 1) for r in rows)
        return max(1, min(cfg.budget, ratio))

    def price_queued(self, cfg: Config) -> None:
        for job in list(self.jobs.values()):
            if job.get("state") == "queued" and job.get("cost") is None:
                self.guarded(job, lambda j: self.write(j["ticket"], {"cost": self.cost_of(j, cfg)}, expect="queued"))

    def class_order(self, cls: str, jobs: list[dict]) -> list[dict]:
        """Oldest front jobs first, then round-robin by team, skipping jobs that raised this decision and Jin
        lane jobs."""
        last: dict = {}

        def note(j: dict) -> None:
            last[j.get("team")] = max(last.get(j.get("team"), 0), j["started"])
        for j in jobs:
            if j.get("class") == cls and j.get("started") is not None and not is_lane_job(j):
                self.guarded(j, note)
        front, regular = [], []
        for j in jobs:
            if (j.get("class") == cls and j.get("state") == "queued" and j["ticket"] not in self.raised
                    and not is_lane_job(j)):
                (front if j.get("front") else regular).append(j)
        return sorted(front, key=lambda j: j["submitted"]) + round_robin(regular, last)

    def head(self, cls: str, jobs: list[dict], startable: Callable[[dict], bool]) -> dict | None:
        """The class's next job: the first in its start order that is startable; a job whose test raises is not."""
        return next((j for j in self.class_order(cls, jobs) if self.guarded(j, startable, False)), None)

    def next_job(self, cfg: Config, guard: Guard) -> tuple[dict, str | None] | None:
        jobs = list(self.jobs.values())
        running = [j for j in jobs if j.get("state") == "running"]
        warm = partial(warm_held, self.ports.files)
        port = partial(self.ports.rules.job_port, files=self.ports.files)

        def rules_ok(job: dict) -> bool:
            if job.get("ting_wait"):
                return False
            return self.ports.rules.startable(job, jobs, guard.hold, warm, port)

        def shared_jin(job: dict) -> bool:
            return job_jin(self.ports, job) and not is_full_prove(job)

        jin_running = [j.get("class") for j in running if shared_jin(j)]
        jin_waiting = [j["class"] for j in jobs if j.get("state") == "queued" and not is_lane_job(j)
                       and self.guarded(j, lambda job: shared_jin(job) and rules_ok(job), False)]

        def startable(job: dict) -> bool:
            if is_full_prove(job) or is_lane_job(job):
                return False
            if job_jin(self.ports, job) and not ccjin_admits(
                    job["class"], jin_running, jin_waiting, cfg.ccjin_slots, DEV_CCJIN_SHARE):
                return False
            return rules_ok(job)

        def eligible(job: dict) -> bool:
            return self.guarded(job, rules_ok, False)

        if (job := long_lane(jobs, eligible)) is not None:
            return job, "long"
        if len(jin_running) < cfg.ccjin_slots:
            for job, lane, reason in self.jin_lanes.routes(jobs, running, eligible):
                if lane is not None:
                    return job | {"lane": lane, "lane_reason": reason}, None
                if job.get("lane_reason") != reason:
                    self.write(job["ticket"], {"lane_reason": reason}, expect="queued")
        return self._regular_job(cfg, jobs, running, startable)

    def _regular_job(self, cfg: Config, jobs: list[dict], running: list[dict],
                     startable: Callable[[dict], bool]) -> tuple[dict, str | None] | None:
        ok = lambda j: self.guarded(j, startable, False)  # noqa: E731
        front = [j for j in jobs if j.get("state") == "running" or j.get("front")]
        team = self.ports.rules.team_slot
        if (job := team(front, CLASSES, ok) or team(jobs, CLASSES, ok)) is not None:
            return job, "team"
        if sum(1 for j in running if j.get("guarantee") == "quick") < QUICK_MAX:
            quick = [j for j in jobs if j.get("state") == "queued" and ok(j)
                     and self.guarded(j, lambda j: is_quick(j, self.history), False)]
            if quick:
                return min(quick, key=lambda j: j.get("submitted") or 0), "quick"
        job = self.ports.rules.class_pick({cls: self.head(cls, jobs, ok) for cls in CLASSES}, pool_jobs(jobs), cfg)
        return None if job is None else (job, None)

    def start_jobs(self, cfg: Config, guard: Guard) -> None:
        self.jin_lanes = JinLanes.load(self.ports, self.conf)
        while (picked := self.next_job(cfg, guard)) is not None:
            self.guarded(picked[0], lambda j: self.start(j, picked[1]))
        self.log_holds(cfg, guard, partial(warm_held, self.ports.files), partial(self.ports.rules.job_port, files=self.ports.files))

    def start(self, job: dict, guarantee: str | None = None) -> None:
        ticket, now = job["ticket"], self.ports.clock.now()
        marked = {"state": "running", "started": now, "position": None, "hold": None}
        if guarantee:
            marked["guarantee"] = guarantee
        if job.get("kind") == "slot":
            if "lane" in job:
                marked.update(lane=job["lane"], lane_reason=job["lane_reason"])
            if self.write(ticket, marked, expect="queued") is not None and "lane" in job:
                runner_log(self.ports, self.q, f"start {ticket} lane {job['lane']}: {job['lane_reason']}")
            return
        prove = job_jin(self.ports, job)
        marked.update(pid=None, record_mtime=None if prove else record_mtime(self.ports.files, job.get("record")))
        if prove or "jin2" in job:
            marked["jin2"] = prove
        if self.write(ticket, marked, expect="queued") is None:
            return
        self.start_child(job | marked, rollback={key: job.get(key) for key in marked})
