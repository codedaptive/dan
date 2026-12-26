from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.read_json import read_json
from dan.buildq.slot.owner_job_path import owner_job_path
from dan.buildq.slot.subcommand import subcommand


def owner_repeats(ports: SlotPorts, ticket: str) -> bool:
    job = read_json(ports.files, owner_job_path(ports, ticket))
    if not isinstance(job, dict):
        return False
    if job.get("jin2"):
        return True
    command = job.get("command")
    return (job.get("kind") == "slot" and bool(command) and Path(command[0]).name == "ccjin"
            and subcommand("ccjin", command[1:]) == "prove")
