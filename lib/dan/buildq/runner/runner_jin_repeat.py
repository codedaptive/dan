from dan.buildq.runner.jin_rerun import jin_rerun
from dan.buildq.runner.runner_log import runner_log
from dan.buildq.slot.creator_fault import creator_fault
from dan.buildq.slot.creator_fields import creator_fields
from dan.buildq.slot.fault_folder import fault_folder


class RunnerJinRepeat:
    def jin_repeat(self, job: dict, rc: int) -> bool:
        step = jin_rerun(rc, bool(job.get("repeated")))
        runner_log(self.ports, self.q, f"{step} {job['ticket']} exit {rc}")
        if step == "repeat":
            self.write(job["ticket"], {"repeats": (job.get("repeats") or 0) + 1}, expect="running")
            self.start_child(job | {"jin2": True}, repeat=True)
            return True
        if step == "settle":
            self.finish_run(job, rc, expect="running")
            return False
        self.settle_for_creator(job, rc)
        return False

    def settle_for_creator(self, job: dict, rc: int) -> dict | None:
        written = self.settle(job, "broken", expect="running", **creator_fields(rc))
        if written is None:
            return None
        creator_fault(self.ports, fault_folder(self.ports, written))
        return written
