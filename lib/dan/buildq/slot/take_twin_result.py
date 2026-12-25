from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.job_log import job_log
from dan.buildq.slot.relay_streams import relay_streams
from dan.buildq.slot.slot_name import SLOT


def take_twin_result(ports: SlotPorts, path: Path, offsets: dict, joined: bool, name: str, line: str) -> None:
    if joined:
        relay_streams(ports, path, offsets)
    if joined and name in SHARED_RUNNING:
        job_log(ports, path, f"{SLOT}: took the result of the same {name} in this tree "
                             f"(job {path.stem})")
    job_log(ports, path, line)
