"""Exclusive flock on a descriptor, released only by closing it."""
from types import ModuleType


class FlockLock:
    def __init__(self, fcntl: ModuleType):
        self._fcntl = fcntl

    def take(self, fd: int, *, wait: bool) -> None:
        self._fcntl.flock(fd, self._fcntl.LOCK_EX | (0 if wait else self._fcntl.LOCK_NB))

    def release(self, fd: int) -> None:
        """Never unlock: a detached child may share this open file description and still need the lock."""
