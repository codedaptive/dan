from pathlib import Path

from dan.buildq.dependencies import SlotPorts


def job_log(ports: SlotPorts, path: Path, line: str) -> None:
    try:
        ports.files.append(path.with_suffix(".log"), f"{line}\n", mode=0o600)
    except OSError:
        pass
