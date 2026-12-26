from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.slot.creator_fault import REASON, creator_fault
from dan.buildq.slot.slot_name import SLOT
from dan.model.exit_fields import exit_fields


def settle_for_creator(ports, job_file: Path, rc: int) -> None:
    """Settles the job broken with the tool's exit and the creator reason, under Q/.lock and only while it still says
    running, then writes the fault line only when that settle wrote. It waits for Q/.lock with no bound, as
    record_exit does: a wait that gave up would let record_exit write done with no fault line. Any failure to settle
    is reported as one stderr line and swallowed."""
    change = {"state": "broken", "finished": ports.clock.now(), "position": None, "hold": None, "reason": REASON,
              **exit_fields(rc, REASON)}
    try:
        written = Queue(ports, job_file.parent).update(job_file.stem, change, expect="running", bounded=False)
    except Exception as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        return
    if written is not None:
        creator_fault(ports, written.get("worktree") or str(ports.cwd))
