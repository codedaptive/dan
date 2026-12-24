from typing import Literal

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.running_twin import running_twin
from dan.buildq.twin_match import SHARED_RUNNING


def shared_join(ports: SlotPorts, name: str, args: list[str], job: dict) -> Literal["wait", "join", "replace"]:
    if name not in SHARED_RUNNING:
        return "replace"
    if job["state"] == "queued" or (job["state"] == "running" and not job.get("stamped")):
        return "wait"
    if not job.get("stamped"):
        return "replace"
    return "join" if running_twin(ports, name, args, job) else "replace"
