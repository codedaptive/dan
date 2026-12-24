from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import Queue
from dan.buildq.slot.is_always import is_always
from dan.buildq.twin_match import twin_match
from dan.model.job_alive import job_alive


def queued_twin(ports: SlotPorts, q: Path, job: dict) -> Path | None:
    if is_always(job):
        return None
    for other in Queue(ports, q).all():
        if is_always(other) or (other.get("kind"), other.get("state")) != ("slot", "queued") or not twin_match(job, other):
            continue
        pid = other.get("pid")
        if pid and pid != ports.pid and job_alive(other, ports.proc.pid_alive):
            return q / f"{other['ticket']}.json"
    return None
