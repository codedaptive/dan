# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.api_resume.activity import _someone_inside, refresh_live_cwds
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
