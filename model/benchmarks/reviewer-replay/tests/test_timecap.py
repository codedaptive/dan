"""Integration tests of run_capped: its normal and error status, its timeout after the grace period, and the
process-group cleanup that ends a grandchild."""
import os
import time

from conftest import _integration_only
from rr.timecap import run_capped


def _gone(pid: int, within_s: float = 2.0) -> bool:
    deadline = time.monotonic() + within_s
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except (ProcessLookupError, PermissionError):
            # PermissionError may mean the PID was reused by another user's process.
            return True
        time.sleep(0.05)
    return False


@_integration_only
def test_hang_times_out():
    t0 = time.monotonic()
    r = run_capped(["/bin/sleep", "30"], 0.5, grace_s=0.5)
    assert r.status == "timeout"
    assert time.monotonic() - t0 < 3.0


@_integration_only
def test_sigterm_ignored_still_killed_after_grace():
    # An ignored signal stays ignored across exec, so the sleep ignores TERM too; only SIGKILL ends it.
    t0 = time.monotonic()
    r = run_capped(["/bin/sh", "-c", 'trap "" TERM; sleep 30'], 0.5, grace_s=0.5)
    wall = time.monotonic() - t0
    assert r.status == "timeout"
    assert wall < 3.0
    assert wall >= 0.9  # cap plus grace: SIGTERM alone did not end it


@_integration_only
def test_grandchild_in_group_killed(tmp_path):
    pidfile = tmp_path / "pid"
    r = run_capped(["/bin/sh", "-c", f'sleep 30 & echo $! > "{pidfile}"; wait'], 0.5, grace_s=0.5)
    assert r.status == "timeout"
    pid = int(pidfile.read_text().strip())
    assert _gone(pid)


@_integration_only
def test_true_is_normal():
    r = run_capped(["true"], 5.0)
    assert r.status == "normal"
    assert r.returncode == 0


@_integration_only
def test_false_is_error():
    r = run_capped(["false"], 5.0)
    assert r.status == "error"
    assert r.returncode == 1
