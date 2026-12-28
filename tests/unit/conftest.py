"""Shared queue and landing fixtures."""
import errno
import importlib
import os
import sys
from types import ModuleType, SimpleNamespace

import pytest


@pytest.fixture
def fake_queue():
    """Returns FakeQueue: a build queue over a job list that records each update and rejects the given tickets."""
    return FakeQueue


class FakeQueue:
    def __init__(self, jobs, rejected=()):
        self.jobs = jobs
        self.rejected = rejected
        self.calls = []

    def all(self):
        return self.jobs

    def update(self, ticket, change, expect=None):
        self.calls.append((ticket, change, expect))
        return None if ticket in self.rejected else {"ticket": ticket, **change}


@pytest.fixture
def finished():
    """Returns a function that builds a finished-process result (returncode 0, empty stdout and stderr by default)."""
    def build(returncode=0, stdout="", stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return build


@pytest.fixture
def worktree_history(shared_files):
    from dan.testing.worktrees import WorktreeHistory
    return WorktreeHistory(shared_files)


@pytest.fixture
def landing_case():
    from dan.fakes.team import RequestTeam
    from dan.testing.landing_folders import folder_case

    ports = folder_case()
    return ports, RequestTeam(ports)


class _Msvcrt(ModuleType):
    LK_UNLCK = 0
    LK_LOCK = 1
    LK_NBLCK = 2
    LK_RLCK = 3
    LK_NBRLCK = 4

    def __init__(self):
        super().__init__("msvcrt")
        self.calls = []
        self.sizes = []
        self.held = {}
        self.failures = 0
        self.release = None

    def locking(self, fd, mode, nbytes):
        stat = os.fstat(fd)
        position = os.lseek(fd, 0, os.SEEK_CUR)
        self.calls.append((fd, mode, position))
        self.sizes.append(stat.st_size)
        region = (stat.st_dev, stat.st_ino, position, nbytes)
        if mode == self.LK_UNLCK:
            if self.held.get(region) != fd:
                raise OSError(errno.EACCES, "region not held")
            del self.held[region]
            return
        for (dev, ino, start, length), owner in list(self.held.items()):
            if (dev, ino) == region[:2] and owner != fd and position < start + length and start < position + nbytes:
                if mode == self.LK_LOCK:
                    self.failures += 1
                    if self.failures == 2 and self.release is not None:
                        self.release()
                    raise OSError(errno.EDEADLK, "lock held")
                raise OSError(errno.EACCES, "lock held")
        self.held[region] = fd


class ReparseStat:
    st_file_attributes = 0x400

    def __init__(self, result):
        self.result = result

    def __getattr__(self, name):
        return getattr(self.result, name)


@pytest.fixture
def reparse_stat():
    return ReparseStat


@pytest.fixture
def windows_files(monkeypatch):
    import dan.adapters

    fake = _Msvcrt()
    with monkeypatch.context() as patch:
        original = {name for name in sys.modules if name.startswith("dan.adapters.")}
        for name in original:
            patch.delitem(sys.modules, name)
        patch.delattr(dan.adapters, "files", raising=False)
        patch.setitem(sys.modules, "fcntl", None)
        patch.setitem(sys.modules, "msvcrt", fake)
        try:
            yield importlib.import_module("dan.adapters.files").LocalFiles(), fake
        finally:
            for name in set(sys.modules) - original:
                if name.startswith("dan.adapters."):
                    sys.modules.pop(name)
