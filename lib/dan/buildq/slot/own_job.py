import json
from pathlib import Path

from dan.buildq.dependencies import SlotPorts


def own_job(ports: SlotPorts, path: Path | None) -> Path | None:
    """`path` when its job was written by this process; None for a twin's job, no job or a job that cannot be read."""
    if path is None:
        return None
    try:
        job = json.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return None
    return path if job.get("pid") == ports.pid else None
