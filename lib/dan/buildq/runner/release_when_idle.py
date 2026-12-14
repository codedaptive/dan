from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.runner.take_runner_lock import take_runner_lock

if TYPE_CHECKING:
    from dan.buildq.queue import Queue


def release_when_idle(ports, q: Path, lock: int, queue: Queue) -> int | None:
    """The runner's step at its idle limit (D506): release Q/.runner.lock first, then list Q once more. A client
    writes its job before it probes the lock, so a job whose client saw the lock held is in this listing, and a job
    written after the release finds the lock free and its client starts a runner. Returns the lock taken again when
    a job is queued or running, else None: the runner exits (also when another runner took the lock first)."""
    ports.files.unlock(lock)
    if not any(job.get("state") in ("queued", "running") for job in queue.all()):
        return None
    return take_runner_lock(ports, q, False)
