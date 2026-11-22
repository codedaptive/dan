"""Exercise selector wiring through the real shell suite."""
import ast
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]


def _run_with_selector(selector_env, selector, extra_env=None):
    return subprocess.run(
        ["bash", str(ROOT / "tests" / "run.sh")],
        env=selector_env(selector, extra_env), capture_output=True, text=True, timeout=1800,
    )


@pytest.mark.parametrize(
    "selector", ["zzz_nomatch_", "rit_"], ids=["no-match", "landing-rit-selector"]
)
def test_real_run_sh_selector_picking_no_case_exits_before_setup(selector_env, selector):
    """A selector picking no case exits before the shell suite's setup."""
    result = _run_with_selector(selector_env, selector)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f"run.sh: CODETEAM_RIT_SELECTOR={selector} picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]


# picks() keeps a case whose name holds the selector literally, starting a word, so
# "a lane" picks the six cases below, from "session link in a lane folder" to
# "a General message for all does not reach a lane", and the run ends after the
# last of them.
SELECTOR = "a lane"
EXPECTED_PASS_LINES = [
    "  PASS session link in a lane folder",
    "  PASS a lane can own several paths",
    "  PASS lane cap: a lane with unread mail is never swapped out",
    "  PASS push-up tells a lane that awaits the feature",
    "  PASS R-2: a lane's PUSHED goes to the orchestrator",
    "  PASS a General message for all does not reach a lane",
]
CONCURRENT_SELECTOR = "push-up lane"
CONCURRENT_EXPECTED_PASS_LINES = ["  PASS push-up lane -> exchange"]


@pytest.fixture(scope="module")
def shared_run(selector_env, shared_run_dir, shared_run_env):
    child = subprocess.Popen(["true"])
    child.wait()
    with pytest.raises(ProcessLookupError):
        os.kill(child.pid, 0)
    scratchpad = ROOT / "scratchpad"
    scratchpad.mkdir(exist_ok=True)
    dead_dirs = [scratchpad / f"{prefix}-{child.pid}" for prefix in ("tests", "fake-zone")]
    created = []
    try:
        for path in dead_dirs:
            path.mkdir()
            created.append(path)
        result = _run_with_selector(selector_env, SELECTOR, shared_run_env(shared_run_dir))
        starts = [ast.literal_eval(line) for line in (shared_run_dir / "python-starts.log").read_text().splitlines()]
        yield result, starts, dead_dirs
    finally:
        for path in created:
            if path.exists():
                shutil.rmtree(path)


def test_real_run_sh_shared_run_removes_dead_run_folders(shared_run):
    _, _, dead_dirs = shared_run
    assert not [path for path in dead_dirs if path.exists()]


def test_real_run_sh_shared_run_only_named_cases_are_reported(shared_run):
    result, _, _ = shared_run
    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stdout + result.stderr
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == EXPECTED_PASS_LINES
    assert lines[-1] == "== 6 passed, 0 failed"


def test_real_run_sh_concurrent_selectors_both_succeed(tmp_path, selector_env, shared_run_env):
    processes = []
    try:
        for name in ("first", "second"):
            log_dir = tmp_path / name
            log_dir.mkdir()
            # Its own session makes each run.sh lead a process group, so cleanup can kill it and every child it
            # started without reaching pytest's group.
            processes.append(subprocess.Popen(
                ["bash", str(ROOT / "tests" / "run.sh")],
                env=selector_env(CONCURRENT_SELECTOR, shared_run_env(log_dir)),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
            ))
        results = [(process, *process.communicate(timeout=1800)) for process in processes]
    finally:
        # A run still going here was cut short (a timeout, or the other spawn failing); its leader is alive, so
        # its group id is still its own.
        for process in processes:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()

    for process, stdout, stderr in results:
        lines = stdout.splitlines()
        assert process.returncode == 0, stdout + stderr
        assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == CONCURRENT_EXPECTED_PASS_LINES
        assert lines[-1] == "== 1 passed, 0 failed"


def test_real_run_sh_shared_run_selector_decision_and_setup(shared_run):
    result, starts, _ = shared_run
    assert "run.sh: CODETEAM_RIT_SELECTOR=a lane: only the cases it names run, with the setup steps" in result.stdout.splitlines()
    assert any(any(arg.endswith("/picks_a_case.py") for arg in argv) for argv in starts)


# These Python starts belong to unpicked checks or steps after the last picked case.
@pytest.mark.parametrize("body, started", [
    ("gitpath", lambda argv: "/usr/bin:/bin" in argv and any("ct._git_env()" in arg for arg in argv)),
    ("patrol", lambda argv: any("assert active==['fresh-req']" in arg for arg in argv)),
    ("api_error_stall", lambda argv: any("apierr.jsonl') is None" in arg for arg in argv)),
    ("lab init", lambda argv: "lab.toml" in argv and "init" in argv),
    ("zone-guard", lambda argv: any(arg.endswith("/zone-guard.py") for arg in argv)),
], ids=["gitpath", "patrol", "api_error_stall", "lab init", "zone-guard"])
def test_real_run_sh_shared_run_unpicked_bodies_do_not_start(shared_run, body, started):
    _, starts, _ = shared_run
    assert not any(started(argv) for argv in starts), f"{body} started"
