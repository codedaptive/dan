from dan.buildq.slot.twin_step_result import TwinStep
from dan.paths.program_name import program_name

SLOT = program_name("codeteam-slot")


def twin_step(job: dict, *, pid_alive: bool, runner_alive: bool, beat_age: float,
              waited: float, stale: float, start_wait: float) -> TwinStep:
    state = job["state"]
    if state == "queued" and not pid_alive:
        return TwinStep("replace")
    if state in ("queued", "running"):
        if not pid_alive and not runner_alive and beat_age > stale and waited > start_wait:
            return TwinStep("end", 75, f"{SLOT}: twin job {job['ticket']} is {state} "
                                       "and the build queue runner is gone; giving up")
        return TwinStep("wait")
    if state == "broken" and job.get("started") is None:
        return TwinStep("replace")
    code = TwinStep.exit_code(job.get("exit"))
    return TwinStep("end", code, f"{SLOT}: twin job {job['ticket']} ended with exit {code}")
