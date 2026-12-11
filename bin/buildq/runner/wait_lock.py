from __future__ import annotations

import fcntl
import os
from pathlib import Path
import threading
from collections.abc import Callable

from buildq.runner.tick_seconds import tick_seconds

_mutex = threading.Lock()                # guards _pending and every _Waiter's `wanted`
_pending: dict[str, _Waiter] = {}        # per lock path, the one helper still blocked in flock


def wait_lock(path: Path, waiting: Callable[[], None] | None, bound: float | None) -> int | None:
    """An fd holding an exclusive flock on path, which the caller closes to release it; None when the lock stayed held
    elsewhere for `bound` seconds. When the helper's blocking flock fails, the wait ends and raises its error, as an
    error opening path or taking the first flock is raised. Bound 0 (or less) tries once without blocking; bound None
    has no limit and waits until the helper gets the lock (or its flock fails), so it never returns None. When the
    lock is held elsewhere and `waiting` is given, a daemon thread calls `waiting` at once and then every
    CODETEAM_BUILDQ_TICK seconds until the wait ends; it is joined before this returns, so no call outlives the wait.
    A LOCK_NB poller can lose each release to the blocked waiters, so the wait is a blocking flock, which is among the
    waiters woken at each release. It blocks in a helper thread, since only the main thread can take an alarm and a
    blocked flock cannot be cancelled. A helper whose wait gave up stays blocked on its own fd, which nothing closes
    under it; the next wait on the same path takes it over rather than starting another, so a holder that never lets
    go costs one thread per lock path. A helper that gets the lock with no wait taking it over lets go at once. A
    process makes its waits on one path one at a time (the runner's writes come from its one tick thread)."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        pass
    except BaseException:
        os.close(fd)
        raise
    with _mutex:
        waiter = _pending.get(str(path))
        once = bound is not None and bound <= 0
        if waiter is not None or once:
            os.close(fd)
        if once:
            return None
        if waiter is None:
            waiter = _pending[str(path)] = _Waiter(str(path), fd)
        waiter.wanted = True
    stop = threading.Event()
    beat = threading.Thread(target=_beat, args=(waiting, stop, tick_seconds()), daemon=True) if waiting else None
    if beat is not None:
        beat.start()
    try:
        waiter.granted.wait(bound)
    finally:
        stop.set()
        if beat is not None:
            beat.join()
        # Read the outcome once, under the mutex: a helper whose flock fails after this has closed its fd, so the
        # fd is handed back only when the lock was granted here.
        with _mutex:
            got, error = waiter.granted.is_set(), waiter.error
            waiter.wanted = got
    if error is not None:
        raise error
    return waiter.fd if got else None


class _Waiter:
    """A helper thread blocked in flock on its own fd. It hands the fd to the wait that wants it, or closes it. If its
    flock fails it closes the fd, leaves _pending so the next wait starts a new helper, and wakes the wait with the
    error."""

    def __init__(self, key: str, fd: int):
        self.key, self.fd = key, fd
        self.wanted = True
        self.error: Exception | None = None
        self.granted = threading.Event()
        threading.Thread(target=self._take, daemon=True).start()

    def _take(self) -> None:
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX)
        except Exception as error:
            with _mutex:
                del _pending[self.key]
                os.close(self.fd)
                self.error = error
                self.granted.set()
            return
        with _mutex:
            del _pending[self.key]
            if self.wanted:
                self.granted.set()
                return
        os.close(self.fd)


def _beat(waiting: Callable[[], None], stop: threading.Event, tick: float) -> None:
    while True:
        try:
            waiting()
        except Exception:
            pass  # A failed beat must never reach the waiting writer; the next tick tries again.
        if stop.wait(tick):
            return
