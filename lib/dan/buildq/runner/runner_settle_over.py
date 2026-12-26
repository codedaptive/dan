from __future__ import annotations

from dan.buildq.job_uses_jin import job_uses_jin
from dan.buildq.runner.runner_log import runner_log
from dan.model.errors import LockStall
from dan.model.exit_fields import exit_fields


class RunnerSettleOver:
    """Runner's settling of a running job it failed on (a stalled write, or JOB_RAISES raises) once its process is
    over (RunnerReconcile.ended)."""

    def settle_over(self, job: dict, rc: int | None, reason: str) -> dict | None:
        """A slot job settles broken with `reason`. A run job settles by RunnerReconcile.finish_run (a ccjin job by its
        exit, a hang-stopped one with its hung reason, any other by its fresh record or the record zone-test answered it
        from), with `reason` where it has no such record; if finish_run raises anything but LockStall, broken with
        `reason`. Every settle here changes the job file only while it still says running, so a job settled on disk
        meanwhile keeps what it has."""
        broken = {"expect": "running", "reason": reason, **exit_fields(rc, reason)}
        if job.get("kind") == "slot":
            return self.settle(job, "broken", **broken)
        try:
            if rc == 4 and job.get("stopped") is None and job_uses_jin(self.ports, job):
                return self.settle_for_creator(job, rc)
            return self.finish_run(job, rc, gone_reason=reason, expect="running")
        except LockStall:
            raise
        except Exception:
            return self.settle(job, "broken", **broken)

    def run_over(self, job: dict, rc: int | None) -> None:
        if rc in (4, 5) and job.get("stopped") is None and job_uses_jin(self.ports, job):
            if self.jin_repeat(job, rc):
                return
        else:
            if job["ticket"] not in self.children:
                runner_log(self.ports, self.q, f"adopt {job['ticket']}: no exit to collect, settled once")
            self.finish_run(job, rc, expect="running")
        self.forget_child(job["ticket"])
