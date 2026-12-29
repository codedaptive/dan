import shutil

import pytest

from dan.adapters.native_cli_probe import NativeCliProbe
from dan.adapters.proc import ProcAdapter
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError
from dan.model.process import Result


@pytest.fixture(params=["fake-available", "fake-unavailable", "proc-available", "proc-failed",
                        "proc-missing", "proc-nonexecutable", "installed"])
def grok_probe(request):
    from dan.fakes.grok import FakeGrok

    case = request.param
    if case == "fake-available":
        return FakeGrok(), None
    if case == "fake-unavailable":
        return FakeGrok(reason="not executable"), "not executable"
    if case == "installed":
        path = shutil.which("grok")
        if path is None:
            pytest.skip("grok is not on PATH")
        return NativeCliProbe(ProcAdapter(), "grok", path=path), None
    proc = FakeProc(FakeClock())
    if case == "proc-available":
        proc.programs["grok"] = lambda call: (0, Result(0))
    elif case == "proc-failed":
        proc.programs["grok"] = lambda call: (0, Result(1, b"", b"probe failed"))
    elif case == "proc-nonexecutable":
        def denied(call):
            raise ProcessError("permission denied")
        proc.programs["grok"] = denied
    expected = {"proc-available": None, "proc-failed": "probe failed",
                "proc-missing": "cannot start", "proc-nonexecutable": "permission denied"}
    return NativeCliProbe(proc, "grok"), expected[case]
