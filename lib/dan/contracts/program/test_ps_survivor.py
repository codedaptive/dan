from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.process import Result


@pytest.fixture
def survivor_setup():
    clock = FakeClock(1234.5)
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock, files=files)
    proc.programs["sleep"] = lambda call: (60.0, Result(0))
    pid = proc.spawn_detached(["sleep"])
    return SimpleNamespace(proc=proc, files=files, clock=clock, path=Path("/state/nested/ps.json"), pid=pid)
