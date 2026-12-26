from __future__ import annotations

from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.slot_name import SLOT
from dan.model.errors import LockStall
from dan.model.exit_fields import exit_fields


def record_exit(ports, job_file: Path, code: int) -> None:
    """Settles the job done with the tool's exit, under Q/.lock and only while it still says running
    (SPEC-build-job-exit §2.3). The wait for Q/.lock is bounded by CODETEAM_BUILDQ_LOCK_WAIT seconds. Any failure
    (Q/.lock that cannot be taken in that time, a write that fails) is reported as one stderr line and swallowed: the
    caller must still end the way the tool did. A LockStall also writes the lock-wait fault line and leaves the job
    as it is for the runner."""
    change = {"state": "done", "finished": ports.clock.now(), "position": None, "hold": None, **exit_fields(code, "")}
    try:
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=True)
    except Exception as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        if isinstance(e, LockStall):
            lock_wait_fault(ports)
