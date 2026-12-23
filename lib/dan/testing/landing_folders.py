"""Folder tests share one in-memory file store, command table and timeline per case."""
import sys
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def folder_case(*roots, **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, clock=clock, files=files, proc=FakeProc(clock, files=files),
                           git_history=FakeGit(clock, files=files), history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse,
                           GATE=3, CONFLICT=2, **services)


@pytest.fixture
def landing_case():
    from dan.fakes.team import RequestTeam

    ports = folder_case()
    return ports, RequestTeam(ports)
