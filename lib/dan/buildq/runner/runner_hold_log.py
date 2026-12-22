from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.constants import CLASSES
from dan.buildq.runner.hkey import hkey
from dan.buildq.runner.hold_reason import hold_reason
from dan.buildq.runner.is_lane_job import is_lane_job
from dan.buildq.runner.lane_hold import lane_hold
from dan.buildq.runner.trim_hold_log import trim_hold_log

if TYPE_CHECKING:
    from dan.buildq.runner.guard import Guard
    from dan.model.queue import Config

TRIM_EVERY = 3600  # seconds between trims: the trim rereads the whole file, the retention is hours


class RunnerHoldLog:
    """Runner's hold log: why each job still queued after a decision waits, appended when it changes to
    buildq-holds.log beside the queue folder. The runner holds Q/.runner.lock, so it is the file's only writer. A
    restart appends after the lines already there. A line is kept while its job file is, or while within the
    config's retention_hours, whichever is longer; a restart does not empty it."""

    def log_holds(self, cfg: Config, guard: Guard, warm: Callable[[object], bool],
                  port: Callable[[dict], str | None]) -> None:
        """One JSON line per queued job whose (hold, behind) differs from the last one logged for its ticket; the
        value is reported but never counts as a change. Tickets no longer queued are forgotten, so a job that queues
        again logs afresh. A queued job whose class is not one of CLASSES (CODETEAM_SLOT_CLASS takes any value) has
        no class head and no pool share to be judged against, so it logs nothing and is not kept. warm is read once
        per lock path and port once per job, per call, so the heads and each hold share one snapshot; a job
        hold_reason finds no hold for logs nothing and is forgotten.
        The lines are appended to self.q.parent / "buildq-holds.log" in one write per call, flushed on close. Before
        that, on this Runner's first call and then at most once every TRIM_EVERY seconds, the file is rewritten
        keeping only lines whose ticket is still in self.jobs (tick has pruned it already, so a line lives while its
        job file does) or whose time is within cfg.retention_hours of now. Hold lines are stamped while the job is
        queued and its file is pruned retention_hours after it finishes, so age alone would drop them first. The
        config is known only per decision, so the trim runs here rather than at start. Lane jobs report their team
        slot holder and lane reason instead of a class hold. Each job's reason and line run through guarded."""
        log = self.q.parent / "buildq-holds.log"
        self._trim_hold_log(log, cfg)
        jobs = list(self.jobs.values())
        warms: dict[object, bool] = {}
        ports: dict[str, str | None] = {}
        warm_now = lambda path: warms[path] if path in warms else warms.setdefault(path, warm(path))  # noqa: E731
        port_now = lambda j: ports[t] if (t := j["ticket"]) in ports else ports.setdefault(t, port(j))  # noqa: E731
        ok = lambda j: self.ports.rules.startable(j, jobs, guard.hold, warm_now, port_now)  # noqa: E731
        heads = {cls: self.head(cls, jobs, ok) for cls in CLASSES}
        queued = [j for j in jobs if j.get("state") == "queued" and j.get("class") in heads]

        def reason(j: dict) -> tuple | None:
            if is_lane_job(j):
                return lane_hold(j, jobs)
            return hold_reason(self.ports.rules, j, jobs, heads, cfg, guard, warm_now, port_now)

        lines = [line for job in queued if (line := self.guarded(job, lambda j: self._hold_line(j, reason(j))))]
        if lines:
            self.ports.files.append(log, "".join(lines))
        waiting = {j["ticket"] for j in queued}
        self.holds = {t: h for t, h in self.holds.items() if t in waiting}

    def _hold_line(self, job: dict, reason: tuple | None) -> str | None:
        """The job's hold line when its (hold, behind) differs from the last one logged, and it is remembered; None
        when it has no hold (it is forgotten) or the same one."""
        if reason is None:
            self.holds.pop(job["ticket"], None)
            return None
        hold, behind, value = reason
        if (hold, behind) == self.holds.get(job["ticket"]):
            return None
        line = json.dumps({"event": "hold", "time": self.ports.clock.now(), "ticket": job["ticket"], "hkey": hkey(job),
                           "worktree": job.get("worktree"), "hold": hold, "behind": behind, "value": value}) + "\n"
        self.holds[job["ticket"]] = (hold, behind)
        return line

    def _trim_hold_log(self, log: Path, cfg: Config) -> None:
        now = self.ports.clock.now()
        if self.trimmed_at is None or now - self.trimmed_at >= TRIM_EVERY:
            trim_hold_log(self.ports.files, log, now - cfg.retention_hours * 3600, frozenset(self.jobs))
            self.trimmed_at = now
