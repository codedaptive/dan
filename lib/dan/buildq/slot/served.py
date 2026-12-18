import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.timefmt.env_seconds import env_seconds


class Served(Exception):
    def __init__(self, code: int | None) -> None:
        self.code = 1 if code is None else code
        super().__init__(self.code)

    @classmethod
    def wait_if_joined(cls, ports: SlotPorts, path: Path, name: str) -> bool:
        """Return false for our own job, true to resubmit after a broken twin."""
        job = json.loads(ports.files.read_text(path))
        if job["pid"] == ports.pid:
            return False
        ports.report(f"codeteam-slot: the same {name} is queued in this tree (job {job['ticket']}); "
                     "waiting on it and taking its result")
        tick = env_seconds("CODETEAM_BUILDQ_TICK", 1.0, env=ports.env)
        while job["state"] in ("queued", "running"):
            ports.clock.sleep(tick)
            job = json.loads(ports.files.read_text(path))
        if job["state"] == "done":
            raise cls(job.get("exit"))
        return True
