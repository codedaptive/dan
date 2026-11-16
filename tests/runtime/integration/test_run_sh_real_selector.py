"""Exercise selector wiring through the real shell suite."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


def _run_with_selector(selector):
    env = os.environ.copy()
    env.pop("CODETEAM_RIT_SELECTOR", None)
    env.pop("CODETEAM_TEST_GROUP", None)
    env["CODETEAM_RIT_SELECTOR"] = selector
    return subprocess.run(
        ["bash", str(ROOT / "tests" / "run.sh")],
        env=env, capture_output=True, text=True, timeout=1800,
    )


def test_real_run_sh_with_a_selector_naming_no_case():
    scratch_tests = ROOT / "scratchpad" / "tests"
    existed_before = scratch_tests.exists()
    result = _run_with_selector("zzz_nomatch_")

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        "run.sh: CODETEAM_RIT_SELECTOR=zzz_nomatch_ picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]
    if not existed_before:
        assert not scratch_tests.exists()


def test_real_run_sh_selector_in_wiring_text_runs_no_setup():
    scratch_tests = ROOT / "scratchpad" / "tests"
    existed_before = scratch_tests.exists()
    scratch_tests.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="selector-sentinel-", dir=scratch_tests)
    os.close(fd)
    sentinel = Path(name)
    try:
        result = _run_with_selector("cases_start")
        assert sentinel.exists(), "run.sh removed the pre-existing sentinel during setup"
        assert result.returncode == 0, result.stdout + result.stderr
        assert result.stdout.splitlines() == [
            "run.sh: CODETEAM_RIT_SELECTOR=cases_start picks no case; nothing ran",
            "== 0 passed, 0 failed",
        ]
    finally:
        sentinel.unlink(missing_ok=True)
        if not existed_before and scratch_tests.exists() and not any(scratch_tests.iterdir()):
            scratch_tests.rmdir()


def test_real_run_sh_selected_check_gets_unselected_setup():
    result = _run_with_selector("lane worktree name")

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS lane worktree name"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=lane worktree name: only the cases it names run" in lines
    assert lines[-1] == "== 1 passed, 0 failed"


def test_real_run_sh_reports_only_the_named_step():
    # code-symbol names one step, which runs its body whatever the selector says; only its result is reported.
    result = _run_with_selector("code-symbol")

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS a code-symbol rg/grep asks CodeGraph first (tests/codegraph-first.sh)"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=code-symbol: only the cases it names run" in lines
    assert lines[-1] == "== 1 passed, 0 failed"


def test_real_run_sh_deep_selected_check_gets_setup_chain():
    selector = "R-2: a lane's PUSHED goes to the orchestrator"
    result = _run_with_selector(selector)

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS R-2: a lane's PUSHED goes to the orchestrator"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=R-2: a lane's PUSHED goes to the orchestrator: only the cases it names run" in lines
    assert lines[-1] == "== 1 passed, 0 failed"
