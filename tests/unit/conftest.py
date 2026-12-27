"""Shared queue and landing fixtures."""
from types import SimpleNamespace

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
