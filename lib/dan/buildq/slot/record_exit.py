from __future__ import annotations

from pathlib import Path

from dan.buildq.queue import Queue
from dan.model.exit_fields import exit_fields


def record_exit(ports, job_file: Path, code: int) -> bool | None:
    change = {"state": "done", "finished": ports.clock.now(), "position": None, "hold": None, **exit_fields(code, "")}
    try:
        return Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=False) is not None
    except Exception as e:
        ports.report(f"codeteam-slot: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        return None
