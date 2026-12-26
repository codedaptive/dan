from pathlib import Path

from dan.buildq.creator_reason import REASON
from dan.buildq.queue import Queue
from dan.buildq.slot.creator_fault import creator_fault
from dan.buildq.slot.creator_fields import creator_fields
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.slot_name import SLOT
from dan.model.errors import LockStall


def settle_for_creator(ports, job_file: Path, rc: int) -> None:
    """Settles the job broken with the tool's exit and the creator reason, under Q/.lock and only while it still says
    running. It writes the creator fault line when that settle wrote, naming the job's worktree, or when the job file
    is gone, naming the caller's folder; a job in another state gets no line. The wait for Q/.lock is bounded by
    CODETEAM_BUILDQ_LOCK_WAIT seconds. A LockStall or OSError from the settle is reported as one stderr line and
    swallowed, and the job is left as it is; a LockStall also writes the lock-wait fault line, carrying the
    creator reason. Any other error is raised."""
    queue = Queue(ports, job_file.parent)
    change = {"state": "broken", "finished": ports.clock.now(), "position": None, "hold": None,
              **creator_fields(rc)}
    try:
        written = queue.update(job_file.stem, change, expect="running")
    except (LockStall, OSError) as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        if isinstance(e, LockStall):
            lock_wait_fault(ports, e, REASON)
        return
    if written is not None or queue.read(job_file.stem) is None:
        creator_fault(ports, fault_folder(ports, written))
