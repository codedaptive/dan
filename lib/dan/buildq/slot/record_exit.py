from __future__ import annotations

from pathlib import Path

from dan.buildq.queue import Queue
from dan.model.exit_fields import exit_fields
from dan.paths.program_name import program_name


def record_exit(ports, job_file: Path, code: int) -> None:
    """Settles the job done with the tool's exit, under Q/.lock and only while it still says running
    (SPEC-build-job-exit §2.3). It waits for Q/.lock with no bound: only this client knows the exit, so a wait that
    gave up would leave it recorded nowhere, and codeteam-slot's queue_lock waits the same way. Any failure (Q/.lock
    that cannot be taken, a write that fails) is reported as one stderr line and swallowed: the caller must still end
    the way the tool did."""
    change = {"state": "done", "finished": ports.clock.now(), "position": None, "hold": None, **exit_fields(code, "")}
    try:
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=False)
    except Exception as e:
        ports.report(f"{program_name('codeteam-slot')}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
