from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.job_log import job_log
from dan.buildq.slot.relay_streams import relay_streams
from dan.buildq.twin_match import SHARED_RUNNING
from dan.paths.program_name import program_name


def take_twin_result(ports: SlotPorts, path: Path, offsets: dict, joined: bool, name: str, line: str) -> None:
    if joined:
        relay_streams(ports, path, offsets)
    if joined and name in SHARED_RUNNING:
        job_log(ports, path, f"{program_name('codeteam-slot')}: took the result of the same {name} in this tree "
                             f"(job {path.stem})")
    job_log(ports, path, line)
