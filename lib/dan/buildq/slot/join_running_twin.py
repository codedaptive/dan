from collections.abc import Callable
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.served import Served
from dan.buildq.slot.shared_join import shared_join


def join_running_twin(ports: SlotPorts, q: Path, name: str, args: list[str], running: Callable) -> None:
    skip = set()
    while (job := running(ports, q, name, args, skip)) is not None:
        if shared_join(ports, name, args, job) != "replace":
            Served.wait_if_joined(ports, q / f"{job['ticket']}.json", name, args)
        skip.add(job["ticket"])
