from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.buildq.runner.ccjin_admits import ccjin_admits
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.runner.constants import DEV_CCJIN_SHARE
from dan.buildq.runner.is_full_prove import is_full_prove
from dan.buildq.runner.pool_totals import pool_totals
from dan.paths.worktree import job_team

if TYPE_CHECKING:
    from dan.model.queue import Config


class CcjinShare:
    """The Jin slots split between dev and the other classes. heads (each class's next job) and regular_ok (a job's
    own holds) are judged without the share; a queued job waits for its side only when nothing but the share would
    hold it."""

    def __init__(self, ports, jobs: list[dict], cfg: Config, heads: dict[str, dict | None],
                 regular_ok: Callable[[dict], bool], guarded: Callable[..., bool | None]) -> None:
        self.ports = ports
        self.slots = cfg.ccjin_slots
        self.running = [j.get("class") for j in jobs if j.get("state") == "running" and self.shared(j)]
        busy_teams = {job_team(j) for j in jobs if j.get("state") == "running"} | {None}
        count, used = pool_totals(jobs)

        def pool_takes(job: dict) -> bool:
            cls = job["class"]
            return all(ports.rules.pool_admits(cls, heads | {cls: head}, count, used, cfg)
                       for head in (heads[cls], job))

        def waits(job: dict) -> bool:
            return self.shared(job) and regular_ok(job) and (job_team(job) not in busy_teams or pool_takes(job))

        self.waiting = [j["class"] for j in jobs if j.get("state") == "queued" and j.get("class") in heads
                        and guarded(j, waits, False)]

    def shared(self, job: dict) -> bool:
        return job_jin(self.ports, job) and not is_full_prove(job)

    def admits(self, job: dict) -> bool:
        return not job_jin(self.ports, job) or ccjin_admits(
            job["class"], self.running, self.waiting, self.slots, DEV_CCJIN_SHARE)

    def fits(self, job: dict) -> bool:
        return not job_jin(self.ports, job) or self.has_free_slot()

    def has_free_slot(self) -> bool:
        return len(self.running) < self.slots
