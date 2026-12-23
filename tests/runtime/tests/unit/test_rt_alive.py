# codechi:test zut
"""Processes.alive returns the process port's answer: false for an exited child, true for a running one."""
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.processes import Processes


@pytest.mark.parametrize(
    ("running", "expected"), [(False, False), (True, True)], ids=["exited", "running"]
)
def test_alive_follows_port_answer(running, expected):
    proc = FakeProc(FakeClock())
    proc.programs["child"] = lambda invocation: (60 if running else 0, Result(0))
    pid = proc.spawn_detached(["child"])
    assert Processes(SimpleNamespace(proc=proc)).alive(pid) is expected
