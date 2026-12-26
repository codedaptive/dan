from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.runner_alive import runner_alive
from dan.buildq.slot.twin_step import twin_step
from dan.buildq.slot.twin_step_result import TwinStep
from dan.model.job_alive import job_alive
from dan.paths.env_name import env_name
from dan.paths.runner_beat_age import runner_beat_age
from dan.timefmt.env_seconds import env_seconds
from dan.timefmt.start_wait_seconds import start_wait_seconds


def twin_observe(ports: SlotPorts, path: Path, job: dict, waited: float) -> TwinStep:
    active = job["state"] in ("queued", "running")
    alive = active and runner_alive(ports, path.parent)
    beat_age = runner_beat_age(path.parent, ports=ports) if active else 0
    return twin_step(
        job, pid_alive=job_alive(job, ports.proc.pid_alive),
        runner_alive=alive,
        beat_age=float("inf") if beat_age is None else beat_age,
        waited=waited, stale=env_seconds(env_name("CODETEAM_BUILDQ_STALE"), 60, env=ports.env),
        start_wait=start_wait_seconds(ports.env),
    )
