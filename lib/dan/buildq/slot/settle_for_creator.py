from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.slot.creator_fault import creator_fault, creator_fields
from dan.buildq.slot.slot_name import SLOT
from dan.model.errors import LockStall


def settle_for_creator(ports, job_file: Path, rc: int) -> None:
    """Settles the job broken with the tool's exit and the creator reason, under Q/.lock and only while it still says
    running, then writes the fault line only when that settle wrote. It waits for Q/.lock with no bound, as
    record_exit does: a wait that gave up would let record_exit write done with no fault line. A LockStall or
    OSError from the settle is reported as one stderr line and swallowed; any other error is raised."""
    change = {"state": "broken", "finished": ports.clock.now(), "position": None, "hold": None,
              **creator_fields(rc)}
    try:
        written = Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=False)
    except (LockStall, OSError) as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        return
    if written is not None:
        creator_fault(ports, written.get("worktree") or str(ports.cwd))
