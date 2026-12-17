"""Start a run or its proof continuation on the same queue ticket."""
import math
from pathlib import Path

from dan.buildq.runner.constants import CLASS_NICE
from dan.buildq.runner.load_config import load_config
from dan.buildq.runner.proof import log_offset
from dan.jin.argv import proof_level
from dan.model.errors import LockStall, ProcessError


class RunnerChild:
    def start_child(self, job, *, repeat=False, rollback=None):
        ticket = job["ticket"]
        try:
            if job.get("jin2"):
                offset = log_offset(self.ports.files, self.q / f"{ticket}.log")
                change = {"log_offset": offset, "pid": None}
                if repeat:
                    change["repeated"] = True
                # Claim this batch and its exact log range before a child can append a byte.
                if self.write(ticket, change, expect="running") is None:
                    self.forget_child(ticket)
                    return
            proc = self.spawn(job)
        except (OSError, ProcessError) as error:
            self.settle(job, "broken", expect="running", reason=f"could not start: {error}")
            self.forget_child(ticket)
            return
        except LockStall:
            raise
        except Exception:
            if rollback is not None:
                self.write(ticket, rollback, expect="running")
            raise
        self.exits.pop(ticket, None)
        self.children[ticket] = proc
        self.watches.pop(ticket, None)
        self.write(ticket, {"pid": proc, "started": self.ports.clock.now()}, expect="running")

    def spawn(self, job: dict) -> int:
        flags = list(job.get("test_flags") or [])
        env = {**job["env"], "CODETEAM_SLOT_HELD": "1", "CODETEAM_BUILDQ_TICKET": job["ticket"]}
        # The job's share of the machine as compile threads (Bob, 2026-11-07): one build started one thread per core,
        # and a few at once ran the load to 150-200 on 18 cores. Its cost units out of the budget, times the cores.
        cfg = load_config(self.ports, self.conf)
        budget = max(1.0, float(cfg.budget))
        jobs = max(2, math.ceil(float(job.get("cost") or 1) * (self.ports.cores) / budget))
        # The landing gate's tests are what every team waits on (Bob, 2026-11-09: moot's gate ran two hours at two
        # compile threads a build and timed out): a land job gets at least land_jobs threads, and runs at normal
        # priority while leads' own builds yield the CPU to it.
        if job.get("class") == "land":
            jobs = max(jobs, int(cfg.land_jobs))
        env["CODETEAM_BUILD_JOBS"] = str(jobs)
        # never below the runner's own: a process that is not root cannot lower its nice (Kong disk-and-gate F-5)
        nice = max(CLASS_NICE.get(job.get("class"), 5), self.ports.priority)

        log = self.q / f"{job['ticket']}.log"
        if job.get("jin2"):
            return self.ports.jin.start_prove(Path(job["worktree"]), level=proof_level(job["worktree"], env),
                                              env=env, log=str(log), nice=nice)
        return self.ports.proc.start_job([job["tool"], "test", *flags, "--", *job["command"]],
                                         cwd=job.get("worktree"), env=env, new_session=True,
                                         stream=False, log=str(log), nice=nice)
