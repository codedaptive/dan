from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.buildq.runner.ccjin_share import CcjinShare
from dan.buildq.runner.constants import CLASSES
from dan.buildq.runner.is_full_prove import is_full_prove
from dan.buildq.runner.is_lane_job import is_lane_job

if TYPE_CHECKING:
    from dan.buildq.dependencies import Ports
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config


class StartRules:
    """Which queued jobs may start, judged on one snapshot: warm is read once per lock path and port once per job."""

    def __init__(self, ports: Ports, head: Callable[..., dict | None], guarded: Callable[..., bool | None],
                 jobs: list[dict], cfg: Config, guard: Guard,
                 warm: Callable[[object], bool], port: Callable[[dict], str | None]) -> None:
        self.rules = ports.rules
        self.jobs = jobs
        self.guard = guard
        self._read_warm = warm
        self._read_port = port
        self._warms: dict[object, bool] = {}
        self._ports: dict[str, str | None] = {}
        heads = {cls: head(cls, jobs, self.regular_ok) for cls in CLASSES}
        self.share = CcjinShare(ports, jobs, cfg, heads, self.regular_ok, guarded)

    def warm(self, path: object) -> bool:
        if path not in self._warms:
            self._warms[path] = self._read_warm(path)
        return self._warms[path]

    def port(self, job: dict) -> str | None:
        ticket = job["ticket"]
        if ticket not in self._ports:
            self._ports[ticket] = self._read_port(job)
        return self._ports[ticket]

    def own_ok(self, job: dict) -> bool:
        """The job's own holds pass: Ting's wait, swap, price, warm and tree."""
        return not job.get("ting_wait") and self.rules.startable(
            job, self.jobs, self.guard.hold, self.warm, self.port)

    def regular_ok(self, job: dict) -> bool:
        """own_ok for a job that neither the long lane nor the Jin lanes take, before the Jin share."""
        return not is_full_prove(job) and not is_lane_job(job) and self.own_ok(job)

    def share_holds(self, job: dict) -> bool:
        return self.regular_ok(job) and not self.share.admits(job)

    def guaranteed(self, job: dict) -> bool:
        return self.regular_ok(job) and self.share.fits(job)

    def startable(self, job: dict) -> bool:
        return self.regular_ok(job) and self.share.admits(job)
