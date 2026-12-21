import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.pid_started import pid_started
from dan.buildq.slot.heartbeat_age import heartbeat_age
from dan.buildq.slot.log_lines import log_lines
from dan.buildq.slot.runner_alive import runner_alive
from dan.buildq.slot.twin_step import TwinStep, twin_step
from dan.timefmt.env_seconds import env_seconds


def _copy_log(ports: SlotPorts, log: Path, offset: int, carry: bytes, *, final: bool) -> tuple[int, bytes]:
    try:
        data = ports.files.read_bytes(log, offset=offset)
    except OSError:
        data = b""
    lines, carry = log_lines(carry, data, final=final)
    for line in lines:
        ports.report(line)
    return offset + len(data), carry


class Served(Exception):
    def __init__(self, code: object) -> None:
        self.code = TwinStep.exit_code(code)
        super().__init__(self.code)

    @classmethod
    def wait_if_joined(cls, ports: SlotPorts, path: Path, name: str) -> bool:
        job = json.loads(ports.files.read_text(path))
        if job["pid"] == ports.pid:
            return False
        ports.report(f"codeteam-slot: the same {name} is queued in this tree (job {job['ticket']}); "
                     "waiting on it and taking its result")
        tick = env_seconds("CODETEAM_BUILDQ_TICK", 1.0, env=ports.env)
        stale = env_seconds("CODETEAM_BUILDQ_STALE", 60, env=ports.env)
        start_wait = env_seconds("CODETEAM_BUILDQ_START_WAIT", 10, env=ports.env)
        start = ports.clock.now()
        log = path.with_suffix(".log")
        offset, carry = 0, b""
        while True:
            offset, carry = _copy_log(ports, log, offset, carry, final=False)
            active = job["state"] in ("queued", "running")
            step = twin_step(
                job, pid_alive=ports.proc.pid_alive(job.get("pid"), started=pid_started(job)),
                runner_alive=active and runner_alive(ports, path.parent),
                beat_age=heartbeat_age(ports, path.parent) if active else 0,
                waited=ports.clock.now() - start, stale=stale, start_wait=start_wait,
            )
            if step.action == "replace":
                return True
            if step.action == "end":
                _copy_log(ports, log, offset, carry, final=True)
                ports.report(step.line)
                raise cls(step.code)
            ports.clock.sleep(tick)
            job = json.loads(ports.files.read_text(path))
