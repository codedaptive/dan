from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import Queue
from dan.model.errors import LockStall
from dan.model.exit_fields import exit_fields


def withdraw_grant(ports: SlotPorts, job_file: Path, why: str) -> None:
    change = {"state": "broken", "finished": ports.clock.now(), "position": None, "hold": None,
              "reason": f"withdrawn: late grant: {why}", **exit_fields(None, "late grant; ARGV did not start")}
    with suppress(LockStall, OSError):
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=True)
