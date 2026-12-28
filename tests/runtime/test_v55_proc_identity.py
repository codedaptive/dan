# codechi:test zit
import sys
import time
from types import SimpleNamespace

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.runtime.processes import Processes
from dan.runtime.rt_registry import RtRegistry


@pytest.fixture
def legacy_timezone(birth, monkeypatch):
    if not isinstance(birth, str) or not birth.startswith("Thu "):
        yield
        return
    try:
        with monkeypatch.context() as env:
            env.setenv("TZ", "America/Chicago")
            time.tzset()
            yield
    finally:
        time.tzset()


@pytest.mark.parametrize(
    "case,birth,stopped,refusal",
    [
        pytest.param("dead", "1767225600.000000", True, None, id="dead"),
        pytest.param("match", "1767225600.000000", True, None, id="new-token-match"),
        pytest.param("normalized", "1767225600.000000", True, None, id="realpath-match"),
        pytest.param("match", "Thu Jan  1 00:00:00 2026", True, None, id="old-token-match"),
        pytest.param("match", "Thu Jan  1 00:00:01 2026", False, "unknown owner", id="old-token-different-second"),
        pytest.param("match", "1767225601.000000", False, "unknown owner", id="reused"),
        pytest.param("absent", None, False, "unknown owner", id="birth-absent"),
        pytest.param("probe", "1767225600.000000", False, "owner probe failed", id="birth-probe-failed"),
        pytest.param("command", "1767225600.000000", False, "is now", id="command-mismatch"),
        pytest.param("cwd", "1767225600.000000", False, "is now", id="cwd-mismatch"),
        pytest.param("no-command", "1767225600.000000", False, "is now", id="command-unreadable"),
        pytest.param("no-cwd", "1767225600.000000", False, "is now", id="cwd-unreadable"),
    ],
)
def test_precise_kill(case, birth, stopped, refusal, shared_files, tmp_path, legacy_timezone):
    clock = FakeClock(1767225600)
    proc = FakeProc(clock)
    proc.programs["worker"] = lambda call: (0 if case == "dead" else 60, Result(0))
    argv = ["worker", "other" if case == "command" else "claude"]
    cwd = {"cwd": tmp_path / "other", "normalized": tmp_path / "nested" / ".."}.get(case, tmp_path)
    pid = proc.spawn_detached(argv, cwd=str(cwd))
    if case == "probe":
        proc.birth = lambda pid: None
    if case == "no-command":
        proc.command = lambda pid: None
    if case == "no-cwd":
        proc.cwd = lambda pid: None
    ports = SimpleNamespace(proc=proc, clock=clock, files=shared_files, stdout=lambda: sys.stdout)
    processes = Processes(ports)
    processes.now = RtRegistry.now.__get__(processes)
    processes.stamp = RtRegistry.stamp.__get__(processes)
    processes.log = RtRegistry.log.__get__(processes)
    processes.KILL_WAIT = 15
    entry = {"pid": pid, "cwd": str(tmp_path)}
    if case != "absent":
        entry["birth"] = birth
    assert processes.precise_kill("cli", entry) is stopped
    assert proc.pid_alive(pid) is not stopped
    if refusal is not None:
        assert refusal in entry["kill_refused"]
    else:
        assert "kill_refused" not in entry
