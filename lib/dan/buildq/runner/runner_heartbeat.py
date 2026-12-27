from __future__ import annotations

import json
from typing import TYPE_CHECKING

from dan.buildq.runner.constants import CLASSES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.is_lane_job import is_lane_job
from dan.buildq.runner.lane_order import lane_order
from dan.buildq.runner.load_config import load_config
from dan.buildq.runner.read_swap import read_swap
from dan.buildq.warm_held import warm_held

if TYPE_CHECKING:
    from dan.model.queue import Config


class RunnerHeartbeat:
    """Runner's forecast and heartbeat: each queued job's place, estimated start and hold, and Q/../queue-runner.json."""

    def hold_of(self, job: dict, guard: Guard) -> str | None:
        """The job file's `hold`, why a queued job is not starting for a reason a reader should see: its worktree's
        warm is running, or the swap guard holds its class. The hold log (RunnerHoldLog) names more kinds."""
        if warm_held(self.ports.files, job.get("warm_lock")):
            return "warm"
        return guard.hold(job["class"])

    def refresh_queued(self, cfg: Config, guard: Guard) -> None:
        """Number each class's regular jobs first, then its lane jobs in route order. Regular jobs use
        history-based finishes; lane jobs use the expected release of their team or pool slot."""
        jobs = list(self.jobs.values())
        finishes = self._class_finishes(jobs)
        lanes = lane_order(jobs)
        lane_estimate = self.jin_lanes.starts(lanes, jobs)
        n = 0
        for cls in CLASSES:
            regular = self.class_order(cls, jobs)
            for place, job in enumerate(regular, 1):
                estimate = finishes[n] if n < len(finishes) else None
                n += 1
                self.guarded(job, lambda j: self.write_forecast(j, place, estimate, guard))
            place = len(regular)
            for job in lanes:
                if job.get("class") != cls or job["ticket"] in self.raised:
                    continue
                place += 1
                self.guarded(job, lambda j: self.write_forecast(j, place, lane_estimate[j["ticket"]], guard))
        self._clear_departed(jobs)

    def _class_finishes(self, jobs: list[dict]) -> list[float]:
        return sorted(f for j in jobs if j.get("state") == "running" and j.get("started") and not is_lane_job(j)
                      and (f := self.guarded(j, self.predicted_finish)) is not None)

    def _clear_departed(self, jobs: list[dict]) -> None:
        for job in jobs:
            if job.get("state") != "queued" and (job.get("position") is not None or job.get("hold") is not None):
                self.guarded(job, lambda j: self.write(j["ticket"], {"position": None, "hold": None}))

    def predicted_finish(self, job: dict) -> float | None:
        """A running job's start plus its history's median wall time; None with no history."""
        wall = self.history.median_wall(hkey(job))
        return None if wall is None else job["started"] + wall

    def write_forecast(self, job: dict, place: int, estimate: float | None, guard: Guard) -> None:
        forecast = {"position": place, "estimated_start": estimate, "hold": self.hold_of(job, guard)}
        if any(job.get(k) != v for k, v in forecast.items()):
            self.write(job["ticket"], forecast, expect="queued")

    def write_heartbeat(self, cfg: Config, guard: Guard, jobs: list[dict]) -> None:
        """Writes Q/../queue-runner.json: this runner's pid, the time, its budget and use, the swap guard, team counts."""
        used = sum(j.get("cost") or 0 for j in jobs if j.get("state") == "running")
        beat = {"pid": self.ports.pid, "beat": self.ports.clock.now(), "budget": cfg.budget, "used": used,
                "swap": guard.swap, "swap_max": guard.swap_max, "swap_hold": guard.swap_hold,
                "teams": self.ports.rules.team_counts(jobs)}
        self.ports.files.write_atomic(self.q.parent / "queue-runner.json", json.dumps(beat), mode=0o644)

    def wait_beat(self, jobs: list[dict]) -> None:
        """write_heartbeat from queue.toml and the swap reading as they are now, for a wait outside a tick."""
        cfg = load_config(self.ports, self.conf)
        self.write_heartbeat(cfg, Guard(read_swap(self.ports), cfg.swap_max), jobs)
