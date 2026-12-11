from __future__ import annotations

import fcntl
import os
from pathlib import Path
import time


def take_runner_lock(q: Path, wait: bool) -> int | None:
    """The fd holding flock on Q/.runner.lock, or None when another runner has it. A runner holds it while it serves
    Q; at an idle exit it releases it, rechecks Q once, and exits or retakes it (release_when_idle)."""
    fd = os.open(q / ".runner.lock", os.O_RDWR | os.O_CREAT, 0o600)
    # Clients (zone-tool, codeteam-slot) probe this lock with a brief LOCK_NB to see whether a runner is alive. A
    # runner starting during such a probe would see the lock held and exit, leaving none; a real runner holds it
    # while it serves Q, so retrying for half a second tells the two apart.
    deadline = time.monotonic() + 0.5
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            return fd
        except BlockingIOError:
            if time.monotonic() >= deadline:
                os.close(fd)
                return None
            time.sleep(0.02)
