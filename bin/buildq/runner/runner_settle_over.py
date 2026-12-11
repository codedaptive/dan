from __future__ import annotations

from buildq.exit_fields import exit_fields
from buildq.runner.lock_stall import LockStall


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
            return self.finish_run(job, rc, gone_reason=reason, expect="running")
        except LockStall:
            raise
        except Exception:
            return self.settle(job, "broken", **broken)
