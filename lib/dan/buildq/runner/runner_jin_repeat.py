from dan.buildq.runner.jin_rerun import jin_rerun
from dan.buildq.runner.runner_log import runner_log


class RunnerJinRepeat:
    def jin_repeat(self, job: dict, rc: int) -> bool:
        n = (job.get("repeats") or 0) + 1
        step = jin_rerun(rc, n - 1, bool(job.get("repeated")))
        runner_log(self.ports, self.q, f"{step} {job['ticket']} exit {rc} after {n - 1} reruns")
        if step == "repeat":
            self.write(job["ticket"], {"repeats": n}, expect="running")
            self.start_child(job | {"jin2": True}, repeat=True)
            return True
        if step == "requeue":
            self.write(job["ticket"], {"state": "queued", "front": True, "pid": None, "started": None,
                                       "position": None, "hold": None, "record_mtime": None, "env_missing": [],
                                       "guarantee": None, "submitter": None, "repeats": n}, expect="running")
        else:
            self.finish_run(job, rc)
        return False
