from __future__ import annotations

import fcntl
import os
import threading
from collections.abc import Callable

from buildq.runner.num import num


def wait_lock(fd: int, waiting: Callable[[], None] | None) -> None:
    """Takes an exclusive flock on fd, blocking until it is free. When the lock is held elsewhere and `waiting` is
    given, a daemon thread calls `waiting` at once and then every CODETEAM_BUILDQ_TICK seconds until the flock
    returns or raises; the thread is joined before this returns, so no call outlives the wait.
    The wait stays a blocking flock rather than a LOCK_NB poll because flock is not first-come-first-served: a poller
    loses every release to the blocked waiters and, under contention, never gets the lock."""
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    except BlockingIOError:
        if waiting is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return
    stop = threading.Event()
    beat = threading.Thread(target=_beat, args=(waiting, stop, num(os.environ.get("CODETEAM_BUILDQ_TICK"), 1.0)),
                            daemon=True)
    beat.start()
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
    finally:
        stop.set()
        beat.join()


def _beat(waiting: Callable[[], None], stop: threading.Event, tick: float) -> None:
    while True:
        try:
            waiting()
        except Exception:
            pass  # A failed beat must never reach the waiting writer; the next tick tries again.
        if stop.wait(tick):
            return
