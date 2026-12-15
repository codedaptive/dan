from __future__ import annotations

import sys

from dan.model.errors import LockStall


class RunnerStall:
    """Runner's settling of a write that gave up waiting for Q/.lock (self.stall, set by Runner.write)."""

    def settle_stall(self) -> None:
        """Settles the job the stalled write was for, with the stall's own words (a wait that gave up, or the error
        that kept Q/.lock from being taken) as the reason where it settles broken, then forgets the stall. A job
        already settled on disk, or gone, is left alone. A queued job settles broken with the never-started exit. A
        running job settles only once its process is gone (RunnerReconcile.ended), by the ordinary rules
        (RunnerSettleOver.settle_over: a ccjin job by its exit, a hang-stopped one with its hung reason, any other by
        its fresh record or the record zone-test answered it from), broken with the stall's words where it has no such
        record or settling it raises, and a slot job broken with the stall's words; a live one keeps running, and stderr
        says so. The stall and the child are forgotten only once the settle returns. A settle that raises LockStall ends
        the tick, with that stall kept (Runner.write) and the child's exit kept for the next decision; one that raises
        any other error prints one stderr line naming the ticket and keeps the stall for the next decision, whose other
        phases go on."""
        stall = self.stall
        try:
            self._settle_stalled(stall)
        except LockStall:
            raise
        except Exception as error:
            print(f"buildq: job {stall.ticket} could not settle after the runner {stall}: {type(error).__name__}: "
                  f"{error}", file=sys.stderr, flush=True)
            return
        self.stall = None

    def _settle_stalled(self, stall: LockStall) -> None:
        job = self.jobs.get(stall.ticket)
        if job is None or job.get("state") not in ("queued", "running"):
            return
        reason = f"the runner {stall}"
        if job["state"] == "queued" or (job.get("jin2") and job.get("pid") is None
                                        and stall.ticket not in self.children):
            self.settle(job, "broken", expect=job["state"], reason=reason)
            return
        over, rc = self.ended(job)
        if not over:
            print(f"buildq: job {stall.ticket} keeps running: its process is alive after the runner {stall}",
                  file=sys.stderr, flush=True)
            return
        self.settle_over(job, rc, reason)
        self.forget_child(stall.ticket)
