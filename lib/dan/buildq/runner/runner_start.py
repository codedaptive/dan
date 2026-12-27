from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import TYPE_CHECKING

from dan.buildq.job_claim_marker import JobClaimMarker
from dan.buildq.job_uses_jin import job_uses_jin
from dan.buildq.runner.claim_job import claim_job
from dan.buildq.runner.constants import CLASSES, QUICK_MAX
from dan.buildq.runner.is_lane_job import is_lane_job
from dan.buildq.runner.is_quick import is_quick
from dan.buildq.runner.job_cost import job_cost
from dan.buildq.runner.long_lane import long_lane
from dan.buildq.runner.record_mtime import record_mtime
from dan.buildq.runner.round_robin import round_robin
from dan.buildq.runner.runner_child import RunnerChild
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.runner.start_rules import StartRules
from dan.buildq.warm_held import warm_held
from dan.model.job_claim import JobClaim

if TYPE_CHECKING:
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config


class RunnerStart(RunnerChild):
    def price_queued(self, cfg: Config) -> None:
        for job in list(self.jobs.values()):
            if job.get("state") == "queued" and job.get("cost") is None:
                self.guarded(job, lambda j: self.write(
                    j["ticket"], {"cost": job_cost(j, cfg, self.history)}, expect="queued"))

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
        jobs = [j for j in self.jobs.values() if j["ticket"] not in self.claimed]
        running = [j for j in jobs if j.get("state") == "running"]
        rules = StartRules(self.ports, self.head, self.guarded, jobs, cfg, guard, partial(warm_held, self.ports.files),
                           partial(self.ports.rules.job_port, files=self.ports.files))

        def eligible(job: dict) -> bool:
            return self.guarded(job, rules.own_ok, False)

        if (job := long_lane(jobs, eligible)) is not None:
            return job, "long"
        if rules.share.has_free_slot():
            for job, lane, reason in self.jin_lanes.routes(jobs, running, eligible):
                if lane is not None:
                    return job | {"lane": lane, "lane_reason": reason}, None
                if job.get("lane_reason") != reason:
                    self.write(job["ticket"], {"lane_reason": reason}, expect="queued")
        return self._regular_job(cfg, jobs, running, rules)

    def _regular_job(self, cfg: Config, jobs: list[dict], running: list[dict],
                     rules: StartRules) -> tuple[dict, str | None] | None:
        guaranteed = partial(self.guarded, work=rules.guaranteed, default=False)
        front = [j for j in jobs if j.get("state") == "running" or j.get("front")]
        team = self.ports.rules.team_slot
        if (job := team(front, CLASSES, guaranteed) or team(jobs, CLASSES, guaranteed)) is not None:
            return job, "team"
        if sum(1 for j in running if j.get("guarantee") == "quick") < QUICK_MAX:
            quick = [j for j in jobs if j.get("state") == "queued" and guaranteed(j)
                     and self.guarded(j, lambda j: is_quick(j, self.history), False)]
            if quick:
                return min(quick, key=lambda j: j.get("submitted") or 0), "quick"
        job = self.ports.rules.class_pick(
            {cls: self.head(cls, jobs, rules.startable) for cls in CLASSES}, jobs, cfg)
        return None if job is None else (job, None)

    def start_jobs(self, cfg: Config, guard: Guard) -> None:
        self.claimed = set()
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
        self.start_run(job, marked)

    def start_run(self, job: dict, marked: dict) -> None:
        ticket = job["ticket"]
        prove = job_uses_jin(self.ports, job)
        marked.update(pid=None, jin2=prove,
                      record_mtime=None if prove else record_mtime(self.ports.files, job.get("record")))
        marker = JobClaimMarker(self.ports.files, self.q)
        claim = JobClaim(self.ports.pid, self.ports.host, marked["started"])
        try:
            if not claim_job(self.ports, marker, ticket, claim, job):
                self.claimed.add(ticket)
                return
            if self.write(ticket, marked, expect="queued") is None:
                marker.remove(ticket)
                return
            self.start_child(job | marked, rollback={key: job.get(key) for key in marked})
        except BaseException:
            if (self.jobs.get(ticket) or {}).get("state") == "queued" and marker.read(ticket) == claim:
                marker.remove(ticket)
            raise
