"""Test the PID liveness probe."""

import os

import pytest

from codeteam_pid_alive import pid_alive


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
    assert pid_alive(pid) is expected
