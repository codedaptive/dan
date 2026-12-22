from __future__ import annotations

import math
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from heapq import heappush, heapreplace
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.is_lane_job import is_lane_job
from dan.buildq.runner.jin_route import jin_route
from dan.buildq.runner.lane_order import lane_order
from dan.buildq.runner.overran_last import overran_last
from dan.paths.worktree import job_team

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports


def _estimate(job: dict) -> float | None:
    value = job.get("jin_estimate_min")
    return value if type(value) in (int, float) else None


@dataclass(frozen=True)
class JinLanes:
    pool_slots: int = 4
    cutoff_min: float = 5.0

    @classmethod
    def load(cls, ports: Ports, path: Path) -> JinLanes:
        try:
            data = tomllib.loads(ports.files.read_text(path))
        except (OSError, ValueError):
            return cls()
        slots = data.get("jin_pool_slots")
        cutoff = data.get("pool_cutoff_min")
        if type(slots) is not int or slots < 0:
            slots = cls.pool_slots
        if type(cutoff) not in (int, float) or not 0 < cutoff < math.inf:
            cutoff = cls.cutoff_min
        return cls(slots, cutoff)

    def routes(self, jobs: list[dict], running: list[dict], eligible: Callable[[dict], bool]
               ) -> Iterator[tuple[dict, str | None, str]]:
        active = [j for j in running if is_lane_job(j)]
        busy = {job_team(j) for j in active if j.get("lane") == "team"}
        pool_free = sum(j.get("lane") == "pool" for j in active) < self.pool_slots
        for job in lane_order(jobs):
            if not eligible(job):
                continue
            lane, reason = jin_route(_estimate(job), overran_last(jobs, job, self.cutoff_min),
                                     self.cutoff_min, job_team(job) not in busy, pool_free)
            yield job, lane, reason

    def _running_finishes(self, jobs: list[dict]) -> tuple[dict[str | None, float | None], list[float], int]:
        team_at: dict[str | None, float | None] = {}
        pool: list[float] = []
        used = 0
        for job in jobs:
            started = job.get("started")
            if job.get("state") != "running" or type(started) not in (int, float) or not is_lane_job(job):
                continue
            estimate = _estimate(job)
            finish = None if estimate is None else started + estimate * 60
            if job.get("lane") == "team":
                team_at[job_team(job)] = finish
            elif job.get("lane") == "pool":
                used += 1
                if finish is not None:
                    heappush(pool, finish)
        return team_at, pool, max(0, self.pool_slots - used)

    def starts(self, order: list[dict], jobs: list[dict]) -> dict[str, float | None]:
        team_at, pool, free = self._running_finishes(jobs)
        starts: dict[str, float | None] = {}
        for job in order:
            team = job_team(job)
            busy = team in team_at
            start = team_at.get(team)
            estimate = _estimate(job)
            if estimate is not None and jin_route(
                estimate, overran_last(jobs, job, self.cutoff_min), self.cutoff_min, False, True
            )[0] == "pool":
                if free:
                    free -= 1
                    starts[job["ticket"]] = None
                    continue
                if busy and pool and (start is None or pool[0] <= start):
                    starts[job["ticket"]] = heapreplace(pool, pool[0] + estimate * 60)
                    continue
            if not busy:
                starts[job["ticket"]] = None
                team_at[team] = None
                continue
            starts[job["ticket"]] = start
            team_at[team] = None if start is None or estimate is None else start + estimate * 60
        return starts
