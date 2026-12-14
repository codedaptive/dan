"""Test the PID liveness probe."""

import os
import subprocess
import sys
import time

import pytest

from dan.adapters import proc

pid_alive = proc.ProcAdapter().pid_alive


@pytest.mark.parametrize("pid, error, expected", [
    pytest.param(None, AssertionError, False, id="none"),
    pytest.param("123", AssertionError, False, id="string"),
    pytest.param(0, AssertionError, False, id="zero"),
    pytest.param(-1, AssertionError, False, id="negative"),
    pytest.param(os.getpid(), None, True, id="current-process"),
    pytest.param(12345, ProcessLookupError, False, id="missing-process"),
    pytest.param(12345, PermissionError, True, id="permission-denied"),
])
def test_pid_alive(monkeypatch, pid, error, expected):
    if error is not None:
        def kill(_pid, _signal):
            raise error

        monkeypatch.setattr(os, "kill", kill)
        monkeypatch.setattr(proc, "_read_proc", lambda _pid: None)
    assert pid_alive(pid) is expected


@pytest.mark.parametrize("started, expected", [
    pytest.param(None, True, id="live"),
    pytest.param(time.time(), True, id="live-started"),
    pytest.param(1.0, False, id="reused"),
])
def test_pid_alive_started(started, expected):
    assert pid_alive(os.getpid(), started=started) is expected


@pytest.mark.parametrize("reap, expected", [
    pytest.param(False, False, id="zombie"),
    pytest.param(True, False, id="gone"),
])
def test_pid_alive_child(reap, expected):
    child = subprocess.Popen([sys.executable, "-c", ""])
    os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
    if reap:
        child.wait()
    try:
        assert pid_alive(child.pid) is expected
    finally:
        child.wait()


SYSTEM_PYTHON = "/usr/bin/python3"
LIB = os.path.join(os.path.dirname(__file__), "..", "..", "..", "lib")


@pytest.mark.skipif(not os.path.exists(SYSTEM_PYTHON), reason="no /usr/bin/python3")
@pytest.mark.parametrize("call", [
    pytest.param("pid_alive(os.getpid())", id="pid"),
    pytest.param("pid_alive(os.getpid(), started=time.time())", id="pid-started"),
])
def test_pid_alive_system_python(call):
    code = f"import os, sys, time; sys.path.insert(0, {LIB!r}); from dan.adapters.proc import ProcAdapter; pid_alive = ProcAdapter().pid_alive; print({call})"
    result = subprocess.run([SYSTEM_PYTHON, "-c", code], capture_output=True, text=True)
    assert (result.returncode, result.stdout.strip()) == (0, "True"), result.stderr
