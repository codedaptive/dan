import subprocess
from types import SimpleNamespace

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter


@pytest.fixture
def gated_processes(processes, tmp_path):
    if not processes.real:
        pytest.skip("survivor cases require real processes")
    proc = ProcAdapter(files=LocalFiles(), clock=SystemClock(), home=tmp_path)
    child = subprocess.Popen(["/bin/sleep", "60"])
    try:
        yield SimpleNamespace(proc=proc, pid=child.pid,
                              path=tmp_path / ".local/state/codeteam/ps-survivor.json")
    finally:
        child.kill()
        child.wait()
