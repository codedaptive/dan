import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.pid_started import pid_started
from dan.timefmt.env_seconds import env_seconds


class Served(Exception):
    def __init__(self, code: object) -> None:
        self.code = code if isinstance(code, int) and not isinstance(code, bool) else 1
        super().__init__(self.code)

    @classmethod
    def wait_if_joined(cls, ports: SlotPorts, path: Path, name: str) -> bool:
        """Return false for our own job, true to replace a twin lost before start."""
        job = json.loads(ports.files.read_text(path))
        if job["pid"] == ports.pid:
            return False
        ports.report(f"codeteam-slot: the same {name} is queued in this tree (job {job['ticket']}); "
                     "waiting on it and taking its result")
        tick = env_seconds("CODETEAM_BUILDQ_TICK", 1.0, env=ports.env)
        while job["state"] in ("queued", "running"):
            if job["state"] == "queued" and not ports.proc.pid_alive(job.get("pid"), started=pid_started(job)):
                return True
            ports.clock.sleep(tick)
            job = json.loads(ports.files.read_text(path))
        if job["state"] == "broken" and job.get("started") is None:
            return True
        raise cls(job.get("exit"))
