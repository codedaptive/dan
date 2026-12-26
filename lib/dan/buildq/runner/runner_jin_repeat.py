from dan.buildq.runner.jin_rerun import jin_rerun
from dan.buildq.runner.runner_log import runner_log
from dan.failures.append_unless_logged import append_unless_logged
from dan.model.exit_fields import exit_fields
from dan.paths.fault_log import fault_log_path

REASON = "ccjin prove exited 4: Jin's setup needs creator"


class RunnerJinRepeat:
    def jin_repeat(self, job: dict, rc: int) -> bool:
        step = jin_rerun(rc, bool(job.get("repeated")))
        runner_log(self.ports, self.q, f"{step} {job['ticket']} exit {rc}")
        if step == "repeat":
            self.write(job["ticket"], {"repeats": (job.get("repeats") or 0) + 1}, expect="running")
            self.start_child(job | {"jin2": True}, repeat=True)
            return True
        if step == "settle":
            self.finish_run(job, rc)
            return False
        self.settle_for_creator(job, rc)
        return False

    def settle_for_creator(self, job: dict, rc: int) -> dict | None:
        written = self.settle(job, "broken", expect="running", reason=REASON, **exit_fields(rc, REASON))
        if written is None:
            return None
        try:
            append_unless_logged(self.ports.files, self.ports.clock, fault_log_path(self.ports.home), tool="ccjin",
                                 version="unknown", reason=REASON, folder=job["worktree"], minutes_lost=0.0)
        except OSError:
            pass
        return written
