"""Exclusive Windows lock on one byte far past any record, so other handles can still read the file."""
import errno
from collections.abc import Callable
from io import SEEK_CUR, SEEK_SET
from types import ModuleType

_OFFSET = 0x7FFFFFFE
_HELD_ELSEWHERE = (errno.EACCES, errno.EDEADLK)


class MsvcrtLock:
    def __init__(self, msvcrt: ModuleType, lseek: Callable[[int, int, int], int]):
        self._msvcrt = msvcrt
        self._lseek = lseek

    def take(self, fd: int, *, wait: bool) -> None:
        mode = self._msvcrt.LK_LOCK if wait else self._msvcrt.LK_NBLCK
        while True:
            try:
                return self._locking(fd, mode)
            except OSError as error:
                if error.errno not in _HELD_ELSEWHERE:
                    raise
                if not wait:
                    raise BlockingIOError(error.errno, error.strerror) from error

    def release(self, fd: int) -> None:
        self._locking(fd, self._msvcrt.LK_UNLCK)

    def _locking(self, fd, mode):
        position = self._lseek(fd, 0, SEEK_CUR)
        try:
            self._lseek(fd, _OFFSET, SEEK_SET)
            self._msvcrt.locking(fd, mode, 1)
        finally:
            self._lseek(fd, position, SEEK_SET)
