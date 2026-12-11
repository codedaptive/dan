from __future__ import annotations

from collections.abc import Callable
import math
import os
import time
from typing import TYPE_CHECKING

import codeteam_class_pick
from codeteam_job_port import job_port
import codeteam_startable
import codeteam_team_slot

from buildq.runner.config import Config
from buildq.runner.constants import CLASS_NICE, CLASSES, QUICK_MAX
from buildq.runner.guard import Guard
from buildq.runner.hkey import hkey
from buildq.runner.is_quick import is_quick
from buildq.runner.load_config import load_config
from buildq.runner.median import median
from buildq.runner.pool_jobs import pool_jobs
from buildq.runner.record_mtime import record_mtime
from buildq.runner.round_robin import round_robin
from buildq.runner.warm_held import warm_held

if TYPE_CHECKING:
    import subprocess


class RunnerStart:
    """Runner's cost, order and start: prices queued jobs, picks the next one, and starts it."""

    def cost_of(self, job: dict, cfg: Config) -> float:
        if job.get("kind") == "slot":
            return cfg.slot_cost
        rows = self.history.recent(hkey(job))
        if not rows:
            return 4 if job["class"] in ("full", "land") else 1
        ratio = median(r["cpu_seconds"] / max(r["wall_seconds"], 1) for r in rows)
        return max(1, min(cfg.budget, ratio))

    def price_queued(self, cfg: Config) -> None:
        for job in list(self.jobs.values()):
            if job.get("state") == "queued" and job.get("cost") is None:
                self.guarded(job, lambda j: self.write(j["ticket"], {"cost": self.cost_of(j, cfg)}, expect="queued"))

    def class_order(self, cls: str, jobs: list[dict]) -> list[dict]:
        """The class's queued jobs in start order (round_robin over each team's last start). A job whose reading
        raises, or that raised earlier in this decision, is left out (RunnerJobRaise.guarded)."""
        last: dict = {}

        def note(j: dict) -> None:
            last[j.get("team")] = max(last.get(j.get("team"), 0), j["started"])
        for j in jobs:
            if j.get("class") == cls and j.get("started") is not None:
                self.guarded(j, note)
        return round_robin([j for j in jobs if j.get("class") == cls and j.get("state") == "queued"
                            and j["ticket"] not in self.raised], last)

    def head(self, cls: str, jobs: list[dict], startable: Callable[[dict], bool]) -> dict | None:
        """The class's next job: the first in its start order that is startable; a job whose test raises is not."""
        return next((j for j in self.class_order(cls, jobs) if self.guarded(j, startable, False)), None)

    def next_job(self, cfg: Config, guard: Guard) -> tuple[dict, str | None] | None:
        """The job to start next and the guarantee it starts under. The team guarantee comes first, ahead of the
        shared pool (Bob 2026-11-17, D555): a team with a startable job waiting and nothing running starts its job
        ("team"), over the budget, the ceilings and the reservation if need be. Then the quick lane (Bob 2026-11-22,
        production D618): while fewer than QUICK_MAX quick jobs run, the oldest queued job that takes seconds
        (is_quick) starts ("quick") outside the budget. Otherwise the shared pool picks among the class heads (None),
        counting no quick job. All three obey the same holds (share/codeteam_startable.py)."""
        jobs = list(self.jobs.values())
        running = [j for j in jobs if j.get("state") == "running"]
        startable = lambda j: codeteam_startable.startable(j, jobs, guard.hold, warm_held, job_port)  # noqa: E731
        ok = lambda j: self.guarded(j, startable, False)  # noqa: E731
        if (job := codeteam_team_slot.team_slot(jobs, CLASSES, ok)) is not None:
            return job, "team"
        if sum(1 for j in running if j.get("guarantee") == "quick") < QUICK_MAX:
            quick = [j for j in jobs if j.get("state") == "queued" and ok(j)
                     and self.guarded(j, lambda j: is_quick(j, self.history), False)]
            if quick:
                return min(quick, key=lambda j: j.get("submitted") or 0), "quick"
        job = codeteam_class_pick.class_pick({cls: self.head(cls, jobs, ok) for cls in CLASSES}, pool_jobs(jobs), cfg)
        return None if job is None else (job, None)

    def start_jobs(self, cfg: Config, guard: Guard) -> None:
        while (picked := self.next_job(cfg, guard)) is not None:
            self.guarded(picked[0], lambda j: self.start(j, picked[1]))
        self.log_holds(cfg, guard, warm_held, job_port)

    def start(self, job: dict, guarantee: str | None = None) -> None:
        """Marks a queued job running (its job file keeps its env while it runs), and for a run job starts
        `zone-tool test` with that env, then writes its pid with `started` stamped after the spawn, so a process found
        later under that pid that started after the stamp reads as a reused pid (pid_started). A job started by a
        guarantee that is not its class's ("team" or "quick") carries it as `guarantee`, written with the mark, so a
        reader of the file can tell why it started; other starts write no such key. A start that fails with an
        OSError or SubprocessError settles the job broken; any other exception puts the job back as it was, still
        queued, and raises."""
        ticket, now = job["ticket"], time.time()
        marked = {"state": "running", "started": now, "position": None, "hold": None}
        if guarantee:
            marked["guarantee"] = guarantee
        if job.get("kind") == "slot":
            # the waiting codeteam-slot execs run_tool.py, which runs its tool
            self.write(ticket, marked, expect="queued")
            return
        marked |= {"pid": None, "record_mtime": record_mtime(job.get("record"))}
        if self.write(ticket, marked, expect="queued") is None:
            return                                                    # a submitter took the job (fallback)
        import subprocess
        try:
            proc = self.spawn(job)
        except (OSError, subprocess.SubprocessError) as e:
            self.settle(job, "broken", reason=f"could not start: {e}")
            return
        except Exception:
            self.write(ticket, {k: job.get(k) for k in marked}, expect="running")
            raise
        self.children[ticket] = proc
        self.write(ticket, {"pid": proc.pid, "started": time.time()})

    def spawn(self, job: dict) -> subprocess.Popen:
        flags = list(job.get("test_flags") or [])
        env = {**job["env"], "CODETEAM_SLOT_HELD": "1", "CODETEAM_BUILDQ_TICKET": job["ticket"]}
        # The job's share of the machine as compile threads (Bob, 2026-11-07): one build started one thread per core,
        # and a few at once ran the load to 150-200 on 18 cores. Its cost units out of the budget, times the cores.
        cfg = load_config(self.conf)
        budget = max(1.0, float(cfg.budget))
        jobs = max(2, math.ceil(float(job.get("cost") or 1) * (os.cpu_count() or 8) / budget))
        # The landing gate's tests are what every team waits on (Bob, 2026-11-09: moot's gate ran two hours at two
        # compile threads a build and timed out): a land job gets at least land_jobs threads, and runs at normal
        # priority while leads' own builds yield the CPU to it.
        if job.get("class") == "land":
            jobs = max(jobs, int(cfg.land_jobs))
        env["CODETEAM_BUILD_JOBS"] = str(jobs)
        # never below the runner's own: a process that is not root cannot lower its nice (Kong disk-and-gate F-5)
        nice = max(CLASS_NICE.get(job.get("class"), 5), os.getpriority(os.PRIO_PROCESS, 0))
        import subprocess
        log = os.open(self.q / f"{job['ticket']}.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            return subprocess.Popen([job["tool"], "test", *flags, "--", *job["command"]], cwd=job.get("worktree"),
                                    env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    start_new_session=True, preexec_fn=lambda: os.setpriority(os.PRIO_PROCESS, 0, nice))
        finally:
            os.close(log)
