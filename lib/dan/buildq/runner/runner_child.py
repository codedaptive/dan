"""Start a run or its proof continuation on the same queue ticket."""
from pathlib import Path

from dan.buildq.runner.build_jobs import build_jobs
from dan.buildq.runner.constants import CLASS_NICE
from dan.model.job_child_env import job_child_env
from dan.buildq.runner.proof import log_offset
from dan.buildq.runner.runner_log import runner_log
from dan.paths.env_name import env_name
from dan.jin.argv import proof_level
from dan.model.errors import JinError, LockStall, ProcessError


def _index_unavailable(error: Exception) -> bool:
    if not isinstance(error, JinError):
        return False
    from dan.model.jin_index_unavailable import JinIndexUnavailable
    return isinstance(error, JinIndexUnavailable)


class RunnerChild:
    def start_child(self, job: dict, *, repeat: bool = False, rollback: dict | None = None) -> None:
        ticket = job["ticket"]
        missing: list[str] = []
        try:
            missing = job_child_env(job, self.ports.env)[1]
            if job.get("jin2"):
                job = self.open_proof(job, repeat)
                if job is None:
                    return
            proc = self.spawn(job)
        except (OSError, ProcessError) as error:
            self.settle_not_started(job, error, missing)
            return
        except LockStall:
            raise
        except Exception as error:
            if _index_unavailable(error):
                self.settle_not_started(job, error, missing)
                return
            if rollback is not None:
                self.write(ticket, rollback, expect="running")
            raise
        self.exits.pop(ticket, None)
        self.children[ticket] = proc
        self.watches.pop(ticket, None)
        self.hang_settings[ticket] = self.ports.rules.settings(job.get("env") or {})
        started = {"pid": proc, "started": self.ports.clock.now(), "env_missing": missing}
        if missing:
            runner_log(self.ports, self.q, f"start {ticket} missing environment: {', '.join(missing)}")
        self.write(ticket, started, expect="running")

    def open_proof(self, job: dict, repeat: bool) -> dict | None:
        """Mark the job's next proof launch; a repeat keeps its operation ID. None when the job is no longer
        running."""
        ticket = job["ticket"]
        operation_id = (repeat and job.get("operation_id")) or self.ports.clock.new_sid()
        change = {"log_offset": log_offset(self.ports.files, self.q / f"{ticket}.log"), "pid": None,
                  "operation_id": operation_id}
        if repeat:
            change["repeated"] = True
        if self.write(ticket, change, expect="running") is None:
            self.forget_child(ticket)
            return None
        return job | {"operation_id": operation_id}

    def settle_not_started(self, job: dict, error: Exception, missing: list[str]) -> None:
        self.settle(job, "broken", expect="running", reason=f"could not start: {error}", env_missing=missing)
        self.forget_child(job["ticket"])

    def spawn(self, job: dict) -> int:
        flags = list(job.get("test_flags") or [])
        env = job_child_env(job, self.ports.env)[0]
        env.update({env_name("CODETEAM_SLOT_HELD"): "1", env_name("CODETEAM_BUILDQ_TICKET"): job["ticket"]})
        env[env_name("CODETEAM_BUILD_JOBS")] = str(
            build_jobs(self.ports, self.q, job, self.ports.cores, conf=self.conf))
        nice = max(CLASS_NICE.get(job.get("class"), 5), self.ports.priority)

        log = self.q / f"{job['ticket']}.log"
        if job.get("jin2"):
            return self.ports.jin.start_prove(Path(job["worktree"]), level=proof_level(job["worktree"], env),
                                              env=env, log=str(log), nice=nice, operation_id=job["operation_id"],
                                              **({"base": job["jin_base"]} if job.get("jin_base") else {}))
        return self.ports.proc.start_job([job["tool"], "test", *flags, "--", *job["command"]],
                                         cwd=job.get("worktree"), env=env, new_session=True,
                                         stream=False, log=str(log), nice=nice)
