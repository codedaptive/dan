from collections.abc import Callable

from dan.buildq.runner.ccjin_admits import ccjin_admits
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.runner.constants import DEV_CCJIN_SHARE
from dan.buildq.runner.is_full_prove import is_full_prove
from dan.buildq.runner.is_lane_job import is_lane_job


class CcjinShare:
    def __init__(self, ports, jobs: list[dict], slots: int, rules_ok: Callable[[dict], bool],
                 guarded: Callable[..., bool | None]) -> None:
        self.ports = ports
        self.slots = slots
        self.running = [j.get("class") for j in jobs if j.get("state") == "running" and self.shared(j)]
        self.waiting = [j["class"] for j in jobs if j.get("state") == "queued" and not is_lane_job(j)
                        and guarded(j, lambda job: self.shared(job) and rules_ok(job), False)]

    def shared(self, job: dict) -> bool:
        return job_jin(self.ports, job) and not is_full_prove(job)

    def admits(self, job: dict) -> bool:
        return not job_jin(self.ports, job) or ccjin_admits(
            job["class"], self.running, self.waiting, self.slots, DEV_CCJIN_SHARE)

    def has_free_slot(self) -> bool:
        return len(self.running) < self.slots
