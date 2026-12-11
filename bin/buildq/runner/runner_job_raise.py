from __future__ import annotations

from collections.abc import Callable
import sys
from typing import TypeVar

from buildq.runner.constants import JOB_RAISES
from buildq.runner.lock_stall import LockStall

T = TypeVar("T")


class RunnerJobRaise:
    """Runner's per-job raise count: a raise in one job's work is tied to that job, so the other jobs go on in the
    same decision. A job that raises in JOB_RAISES decisions in a row stops failing every decision: a queued one
    settles broken; a running one settles once its process is over (RunnerReconcile.ended), by the ordinary rules
    (RunnerSettleOver.settle_over: a ccjin job by its exit, a hang-stopped one with its hung reason, any other by its
    fresh record or the record zone-test answered it from), broken with the error where it has no such record or
    settling it raises, and a running slot job broken with the error. A settled one only sits out. `raised` holds the
    tickets that raised in this decision, `raise_counts` each one's decisions in a row. A job that raised stays in the
    snapshot, so the rules that read the whole queue (a running job holding its worktree and port, its team's slot, the
    pool's use) still count it, while every per-job phase skips it. The runner never kills work it cannot judge, so a
    live job that raises keeps running, keeps its child, and holds its worktree and port as any running job does."""

    def new_decision(self) -> None:
        """Starts a decision's count: a job that did not raise in the decision before forgets its count."""
        self.raise_counts = {t: n for t, n in self.raise_counts.items() if t in self.raised}
        self.raised = set()

    def guarded(self, job: dict, work: Callable[[dict], T], default: T | None = None) -> T | None:
        """work(job), or `default` when it raises or when the job already raised in this decision. A raise leaves
        the job out of the decision's later phases (its ticket joins `raised`; it stays in the snapshot), and from the
        JOB_RAISES-th decision in a row a queued job settles broken with the exception in the reason, a running one
        settles once its process is over (_settle_raised), and a done or broken one never (_job_raised). A LockStall
        is not the job's: it ends the tick."""
        if job["ticket"] in self.raised:
            return default
        try:
            return work(job)
        except LockStall:
            raise
        except Exception as error:
            self._job_raised(job, error)
            return default

    def _job_raised(self, job: dict, error: Exception) -> None:
        """Leaves the job out of the decision's per-job phases. A queued job, a running one, or one the runner has a
        child for has its raise counted, and at JOB_RAISES or more in a row settles (_settle_raised). Any other job
        (done or broken) is never rewritten: it only sits out. This runs inside guarded's except branch, so only
        LockStall leaves it: any other error from settling prints one stderr line and leaves the job and its count in
        place for the next decision."""
        ticket = job["ticket"]
        self.raised.add(ticket)
        live = job.get("state") == "running" or ticket in self.children
        if not live and job.get("state") != "queued":
            return
        count = self.raise_counts[ticket] = self.raise_counts.get(ticket, 0) + 1
        if count < JOB_RAISES:
            return
        try:
            self._settle_raised(job, error, count, live)
        except LockStall:
            raise
        except Exception as failure:
            print(f"buildq: job {ticket} could not settle broken: {type(failure).__name__}: {failure}",
                  file=sys.stderr, flush=True)

    def _settle_raised(self, job: dict, error: Exception, count: int, live: bool) -> None:
        """A queued job settles broken with the never-started exit, while it is still queued on disk; a running one
        (or one with a child) once that process is over, through settle_over with the raise as the reason where it
        settles broken, and while it runs it is left alone, with stderr saying so the first time it reaches the
        limit. The child and the count are forgotten only once the settle returns, so a settle that raises keeps
        them for the next decision."""
        ticket = job["ticket"]
        reason = f"the runner raised on this job in {count} decisions in a row: {type(error).__name__}: {error}"
        if not live:
            self.settle(job, "broken", expect="queued", reason=reason)
            del self.raise_counts[ticket]
            return
        over, rc = self.ended(job)
        if not over:
            if count == JOB_RAISES:
                print(f"buildq: job {ticket} keeps running: the runner raised on it in {count} decisions in a row, and "
                      "it settles once its process is over", file=sys.stderr, flush=True)
            return
        self.settle_over(job, rc, reason)
        self.children.pop(ticket, None)
        del self.raise_counts[ticket]
