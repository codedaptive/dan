# codechi:test zut
"""The session uses the process port even when signalling is denied."""
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.processes import Processes


@pytest.mark.parametrize(
    ("stat", "expected"), [(5, False), (2, True)], ids=["zombie", "live"]
)
def test_alive_permission_denied(stat, expected):
    proc = FakeProc(FakeClock())
    proc.programs["child"] = lambda invocation: (0 if stat == 5 else 60, Result(0))
    pid = proc.spawn_detached(["child"])
    proc.denied.add(pid)
    assert Processes(SimpleNamespace(proc=proc)).alive(pid) is expected
