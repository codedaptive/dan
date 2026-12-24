from __future__ import annotations

from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.pid_started import pid_started
from dan.buildq.queue import Queue
from dan.buildq.slot.slot_always import SlotAlways


def queued_twin(ports: SlotPorts, q: Path, job: dict) -> Path | None:
    if job.get(SlotAlways.JOB_FLAG):
        return None
    for other in Queue(ports, q).all():
        if other.get(SlotAlways.JOB_FLAG):
            continue
        if (other.get("kind"), other.get("state"), other.get("worktree"), other.get("command")) != (
                "slot", "queued", job["worktree"], job["command"]):
            continue
        pid = other.get("pid")
        if pid and pid != ports.pid and ports.proc.pid_alive(pid, started=pid_started(other)):
            return q / f"{other['ticket']}.json"
    return None
