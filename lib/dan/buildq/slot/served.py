import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.job_log import job_log
from dan.buildq.slot.relay_streams import relay_streams
from dan.buildq.slot.shared_join import shared_join
from dan.buildq.slot.take_twin_result import take_twin_result
from dan.buildq.slot.twin_observe import twin_observe
from dan.buildq.slot.twin_step_result import TwinStep
from dan.buildq.twin_match import SHARED_RUNNING
from dan.paths.env_name import env_name
from dan.paths.program_name import program_name
from dan.timefmt.env_seconds import env_seconds


class Served(Exception):
    def __init__(self, code: object) -> None:
        self.code = TwinStep.exit_code(code)
        super().__init__(self.code)

    @classmethod
    def wait_if_joined(cls, ports: SlotPorts, path: Path, name: str, args: list[str]) -> bool:
        job = json.loads(ports.files.read_text(path))
        if job["pid"] == ports.pid:
            return False
        tick = env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1.0, env=ports.env)
        start = ports.clock.now()
        offsets = {1: 0, 2: 0}
        shared = name in SHARED_RUNNING
        joined = not shared
        if joined:
            job_log(ports, path, f"{program_name('codeteam-slot')}: the same {name} is {job['state']} in this tree "
                                 f"(job {job['ticket']}); waiting on it and taking its result")
        while True:
            if shared:
                verdict = shared_join(ports, name, args, job)
                if verdict == "replace":
                    return True
                joined = verdict == "join"
            else:
                offsets = relay_streams(ports, path, offsets)
            step = twin_observe(ports, path, job, ports.clock.now() - start)
            if step.action == "replace":
                return True
            if step.action == "end":
                take_twin_result(ports, path, offsets, joined, name, step.line)
                raise cls(step.code)
            ports.clock.sleep(tick)
            job = json.loads(ports.files.read_text(path))
