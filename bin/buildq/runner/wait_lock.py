from __future__ import annotations

import fcntl
import threading
from collections.abc import Callable

from buildq.runner.tick_seconds import tick_seconds


def wait_lock(fd: int, waiting: Callable[[], None] | None) -> None:
    """Takes an exclusive flock on fd, blocking until it is free. When the lock is held elsewhere and `waiting` is
    given, a daemon thread calls `waiting` at once and then every CODETEAM_BUILDQ_TICK seconds until the flock
    returns or raises; the thread is joined before this returns, so no call outlives the wait.
    A LOCK_NB poller can lose each release to the blocked waiters, so the wait stays a blocking flock, which is
    among the waiters woken at each release."""
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return
    except BlockingIOError:
        if waiting is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
            return
    stop = threading.Event()
    beat = threading.Thread(target=_beat, args=(waiting, stop, tick_seconds()), daemon=True)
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
