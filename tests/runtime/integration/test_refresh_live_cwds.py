# codechi:test zit
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.api_resume.activity import _last_activity, _someone_inside, refresh_live_cwds
from dan.ports.session import SweepState


def test_refresh_live_cwds_reloads_the_cached_process_listing():
    root = Path("/nonexistent-root-xyz")
    clock = FakeClock()
    proc = FakeProc(clock)
    ports = SimpleNamespace(proc=proc, files=FakeFiles(root, clock=clock), state=SweepState())
    calls = []

    def listing(request):
        calls.append(request.argv)
        folder = "first" if len(calls) == 1 else "second"
        return 0, Result(0, f"p123\nn{root}/{folder}/subdir\n".encode())

    proc.programs["lsof"] = listing
    assert _someone_inside(ports, root / "first") is True
    assert _someone_inside(ports, root / "second") is False
    assert len(calls) == 1
    assert refresh_live_cwds(ports) is None
    assert ports.state.cwds is None
    assert len(calls) == 1
    assert _someone_inside(ports, root / "first") is False
    assert _someone_inside(ports, root / "second") is True
    assert len(calls) == 2


def _bare_ports(root):
    clock = FakeClock()
    err = io.StringIO()
    ports = SimpleNamespace(proc=FakeProc(clock), files=FakeFiles(root, clock=clock), state=SweepState(),
                            clock=clock, stderr=lambda: err)
    return ports, err


def test_a_timed_out_lsof_keeps_the_tree():
    root = Path("/nonexistent-root-xyz")
    ports, err = _bare_ports(root)
    calls = []

    def stalled(request):
        calls.append(request.argv)
        return 30, Result(0, b"")

    ports.proc.programs["lsof"] = stalled
    assert _someone_inside(ports, root / "first") is True
    assert _someone_inside(ports, root / "second") is True
    assert len(calls) == 1
    assert err.getvalue().count("\n") == 1
    refresh_live_cwds(ports)
    ports.proc.programs["lsof"] = lambda request: (0, Result(0, f"p1\nn{root}/first\n".encode()))
    assert _someone_inside(ports, root / "second") is False


@pytest.mark.parametrize("stalled", ["log", "status"])
def test_a_timed_out_git_read_reads_as_active_now(stalled):
    root = Path("/nonexistent-root-xyz")
    ports, err = _bare_ports(root)
    ports.proc.programs["git"] = lambda request: (
        (30, Result(0)) if request.argv[3] == stalled else (0, Result(0, b"0" if request.argv[3] == "log" else b"")))
    start = ports.clock.now()
    assert _last_activity(ports, root) == start + 10
    assert err.getvalue().count("\n") == 1
