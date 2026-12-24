from __future__ import annotations

from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import Queue
from dan.buildq.slot.slot_always import SlotAlways
from dan.paths.pid_started import pid_started


def queued_twin(ports: SlotPorts, q: Path, job: dict) -> Path | None:
    if job.get(SlotAlways.JOB_FLAG) or not Path(job["folder"]).is_absolute():
        return None
    for other in Queue(ports, q).all():
        if other.get(SlotAlways.JOB_FLAG):
            continue
        if (other.get("kind"), other.get("state"), other.get("worktree"), other.get("folder"),
            other.get("command")) != (
                "slot", "queued", job["worktree"], job["folder"], job["command"]):
            continue
        pid = other.get("pid")
        if pid and pid != ports.pid and ports.proc.pid_alive(pid, started=pid_started(other)):
            return q / f"{other['ticket']}.json"
    return None
