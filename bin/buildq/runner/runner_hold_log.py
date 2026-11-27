from __future__ import annotations

from collections.abc import Callable
import json
import sys
import time

import codeteam_startable

from buildq.runner.config import Config
from buildq.runner.constants import CLASSES
from buildq.runner.guard import Guard
from buildq.runner.hkey import hkey
from buildq.runner.hold_reason import hold_reason


class RunnerHoldLog:
    """Runner's hold log: why each job still queued after a decision waits, written to stderr (run/buildq.log under
    launchd, kept past the job file's retention) when it changes."""

    def log_holds(self, cfg: Config, guard: Guard, warm: Callable[[object], bool],
                  port: Callable[[dict], str | None]) -> None:
        """One JSON line per queued job whose (hold, behind) differs from the last one logged for its ticket; the
        value is reported but never counts as a change. Tickets no longer queued are forgotten, so a job that queues
        again logs afresh. A queued job whose class is not one of CLASSES (CODETEAM_SLOT_CLASS takes any value) has
        no class head and no pool share to be judged against, so it logs nothing and is not kept."""
        jobs = list(self.jobs.values())
        ok = lambda j: codeteam_startable.startable(j, jobs, guard.hold, warm, port)  # noqa: E731
        heads = {cls: self.head(cls, jobs, ok) for cls in CLASSES}
        queued = [j for j in jobs if j.get("state") == "queued" and j.get("class") in heads]
        for job in queued:
            hold, behind, value = hold_reason(job, jobs, heads, cfg, guard, warm, port)
            if (hold, behind) == self.holds.get(job["ticket"]):
                continue
            self.holds[job["ticket"]] = (hold, behind)
            print(json.dumps({"event": "hold", "time": time.time(), "ticket": job["ticket"], "hkey": hkey(job),
                              "worktree": job.get("worktree"), "hold": hold, "behind": behind, "value": value}),
                  file=sys.stderr, flush=True)
        waiting = {j["ticket"] for j in queued}
        self.holds = {t: h for t, h in self.holds.items() if t in waiting}
