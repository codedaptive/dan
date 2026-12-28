# codechi:test zut
import signal
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.ports.session import SweepState
from dan.runtime.api_resume.activity import _someone_inside, refresh_live_cwds


def test_refresh_live_cwds_reloads_the_cached_process_listing():
    root = Path("/nonexistent-root-xyz")
    clock = FakeClock()
    proc = FakeProc(clock)
    ports = SimpleNamespace(proc=proc, files=FakeFiles(root, clock=clock), state=SweepState())
    proc.programs["worker"] = lambda request: (3600, Result(0))
    first = proc.spawn_detached(["worker"], cwd=f"{root}/first/subdir")

    assert _someone_inside(ports, root / "first") is True
    assert _someone_inside(ports, root / "first" / "subdir") is True
    proc.spawn_detached(["worker"], cwd=f"{root}/second/subdir")
    assert _someone_inside(ports, root / "second") is False

    proc.signal(first, signal.SIGTERM)
    assert refresh_live_cwds(ports) is None
    assert ports.state.cwds is None
    assert _someone_inside(ports, root / "first") is False
    assert _someone_inside(ports, root / "second") is True


def _listing_fails():
    raise ProcessError("listing failed")


@pytest.mark.parametrize(
    "cwds,expected,cached",
    [
        (_listing_fails, False, []),
        (lambda: {101: None, 102: "/nonexistent-root-xyz/first/subdir"}, True, ["/nonexistent-root-xyz/first/subdir"]),
    ],
    ids=["listing-fails", "unreadable-cwd-skipped"],
)
def test_someone_inside_caches_the_listed_cwds(cwds, expected, cached):
    root = Path("/nonexistent-root-xyz")
    clock = FakeClock()
    proc = FakeProc(clock)
    proc.cwds = cwds
    ports = SimpleNamespace(proc=proc, files=FakeFiles(root, clock=clock), state=SweepState())

    assert _someone_inside(ports, root / "first") is expected
    assert ports.state.cwds == cached
