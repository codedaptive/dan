from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.pid_started import pid_started
from dan.buildq.queue import Queue
from dan.buildq.slot.is_always import is_always


def queued_twin(ports: SlotPorts, q: Path, job: dict) -> Path | None:
    if is_always(job):
        return None
    for other in Queue(ports, q).all():
        if is_always(other) or (other.get("kind"), other.get("state"), other.get("worktree"),
                                   other.get("command")) != ("slot", "queued", job["worktree"], job["command"]):
            continue
        pid = other.get("pid")
        if pid and pid != ports.pid and ports.proc.pid_alive(pid, started=pid_started(other)):
            return q / f"{other['ticket']}.json"
    return None
