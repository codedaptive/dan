"""run_side_by_side with real `sh -c` children: they run at once, the CLI's exit code, and the conditional heartbeat.

Real processes and real waits make these integration tests (rule 11), not unit tests.
"""
import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

SCRIPT = Path(__file__).resolve().parents[3] / "bin/land_v55/run_side_by_side.py"
spec = importlib.util.spec_from_file_location("run_side_by_side_integration", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def wait_for(mine, theirs):
    """Touch my marker, then wait at most 5 s for theirs; exit 0 only if it appeared."""
    return (f"touch {mine}; i=0; while [ ! -e {theirs} ] && [ $i -lt 50 ]; do sleep 0.1; i=$((i+1)); done; "
            f"test -e {theirs}")


def test_two_workers_run_two_commands_at_once(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    out = io.StringIO()
    assert mod.run_side_by_side([wait_for(a, b), wait_for(b, a)], workers=2, out=out) is True
    assert "all passed  side by side: 2 commands (" in out.getvalue()


def test_cli_exits_1_when_one_fails():
    done = subprocess.run([sys.executable, str(SCRIPT), "echo hi", "exit 3"], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 1
    assert "hi\nPASS echo hi (exit 0, " in done.stdout
    assert "FAIL exit 3 (exit 3, " in done.stdout
    assert done.stdout.endswith("FAIL side by side: 1 of 2 failed: exit 3\n")


def test_cli_exits_0_when_all_pass():
    done = subprocess.run([sys.executable, str(SCRIPT), "true", "echo out >&2"], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 0
    assert "out\nPASS echo out >&2 (exit 0, " in done.stdout
    assert "all passed  side by side: 2 commands (" in done.stdout


def test_heartbeat_names_a_running_command_that_prints():
    out = io.StringIO()
    command = "for i in 1 2 3 4 5 6 7 8; do echo tick; sleep 0.1; done"
    assert mod.run_side_by_side([command], interval=0.2, out=out) is True
    assert f"running: {command} (" in out.getvalue()


def test_heartbeat_stays_silent_while_the_running_command_is_silent():
    out = io.StringIO()
    assert mod.run_side_by_side(["sleep 1"], interval=0.2, out=out) is True
    assert "running:" not in out.getvalue()
    assert out.getvalue().startswith("PASS sleep 1 (exit 0, ")
