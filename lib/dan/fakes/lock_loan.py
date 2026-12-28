"""A fake child's share of a lock its parent holds."""
from threading import Condition

from dan.fakes.clock import FakeClock
from dan.model.errors import FileError, ProcessError


class LockLoan:
    """Counts the child among the record's holders from begin to end. Its end wakes every waiter."""

    def __init__(self, record, changed: Condition):
        self._record = record
        self._changed = changed
        self._active = False

    @classmethod
    def borrow(cls, files, token: int | None) -> "LockLoan | None":
        if token is None or files is None:
            return None
        try:
            return files.lend(token)
        except FileError as e:
            raise ProcessError(str(e)) from e

    def begin(self, clock: FakeClock, seconds: float) -> None:
        if seconds <= 0:
            return
        clock.call_later(seconds, self.end)
        with self._changed:
            self._record.holders += 1
            self._active = True

    def end(self) -> None:
        with self._changed:
            if self._active:
                self._active = False
                self._record.holders -= 1
                self._changed.notify_all()
