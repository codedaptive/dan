from __future__ import annotations

import fcntl
import os
from pathlib import Path

from buildq.runner.queue import Queue
from buildq.runner.take_runner_lock import take_runner_lock


def release_when_idle(q: Path, lock: int, queue: Queue) -> int | None:
    """The runner's step at its idle limit (D506): release Q/.runner.lock first, then list Q once more. A client
    writes its job before it probes the lock, so a job whose client saw the lock held is in this listing, and a job
    written after the release finds the lock free and its client starts a runner. Returns the lock taken again when
    a job is queued or running, else None: the runner exits (also when another runner took the lock first)."""
    fcntl.flock(lock, fcntl.LOCK_UN)
    os.close(lock)
    if not any(job.get("state") in ("queued", "running") for job in queue.all()):
        return None
    return take_runner_lock(q, False)
