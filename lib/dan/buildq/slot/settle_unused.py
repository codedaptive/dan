from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.model.errors import LockStall
from dan.model.exit_fields import exit_fields


def settle_unused(ports, job_file: Path, reason: str) -> bool:
    """Settles a job its call will not use as broken with `reason`, under Q/.lock: a queued job, else one the runner
    granted meanwhile. True when a write landed; False when the job is in neither state or Q/.lock fails, and a
    write that gives up on Q/.lock writes the lock-wait fault line."""
    change = {"state": "broken", "finished": ports.clock.now(), "position": None, "hold": None, "reason": reason,
              **exit_fields(None, reason)}
    queue = Queue(ports, job_file.parent)
    try:
        return any(queue.update(job_file.stem, change, expect=state) is not None
                   for state in ("queued", "running"))
    except LockStall as e:
        lock_wait_fault(ports, e, purpose="settle the job")
        return False
    except OSError:
        return False
