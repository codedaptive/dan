from __future__ import annotations

from typing import TYPE_CHECKING

from dan.buildq.runner.bad_fields import bad_fields
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.load_config import load_config
from dan.buildq.runner.read_swap import read_swap

if TYPE_CHECKING:
    from dan.buildq.runner.runner import Runner


class StartupQueue:
    """The runner's queue as its startup settle uses it: while an update waits for Q/.lock, the runner's heartbeat is
    rewritten every CODETEAM_BUILDQ_TICK seconds from the jobs last listed, a field of the wrong type read as None."""

    def __init__(self, runner: Runner):
        self.runner = runner
        self.jobs: list[dict] = []

    def all(self) -> list[dict]:
        jobs = self.runner.queue.all()
        self.jobs = [job | dict.fromkeys(bad_fields(job)) for job in jobs]
        return jobs

    def update(self, ticket: str, change: dict, expect: str | None = None) -> dict | None:
        return self.runner.queue.update(ticket, change, expect, waiting=self._beat)

    def _beat(self) -> None:
        cfg = load_config(self.runner.ports, self.runner.conf)
        self.runner.write_heartbeat(cfg, Guard(read_swap(self.runner.ports), cfg.swap_max), self.jobs)
