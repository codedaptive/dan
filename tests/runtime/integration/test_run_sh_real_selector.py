"""Exercise selector wiring through the real shell suite."""
import ast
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


def _run_with_selector(selector, extra_env=None):
    env = os.environ.copy()
    env.pop("CODETEAM_RIT_SELECTOR", None)
    env.pop("CODETEAM_TEST_GROUP", None)
    env.update(extra_env or {})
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


def test_real_run_sh_selected_check_gets_unselected_setup(tmp_path):
    (tmp_path / "usercustomize.py").write_text('''import os
import sys
with open(os.environ["CASE_PY_LOG"], "a") as log:
    log.write(repr(sys.orig_argv) + "\\n")
''')
    log_path = tmp_path / "python-starts.log"
    pythonpath = str(tmp_path)
    if os.environ.get("PYTHONPATH"):
        pythonpath += os.pathsep + os.environ["PYTHONPATH"]
    result = _run_with_selector(
        "lane worktree name", {"PYTHONPATH": pythonpath, "CASE_PY_LOG": str(log_path)}
    )

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS lane worktree name"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=lane worktree name: only the cases it names run, with the setup steps" in lines
    assert lines[-1] == "== 1 passed, 0 failed"

    starts = [ast.literal_eval(line) for line in log_path.read_text().splitlines()]
    assert any(any(arg.endswith("/picks_a_case.py") for arg in argv) for argv in starts)
    unpicked_bodies = [
        name for name, ran in [
            ("gitpath", any("/usr/bin:/bin" in argv and any("ct._git_env()" in arg for arg in argv)
                            for argv in starts)),
            ("patrol", any(any("assert active==['fresh-req']" in arg for arg in argv) for argv in starts)),
            ("api_error_stall", any(any("apierr.jsonl') is None" in arg for arg in argv) for argv in starts)),
            ("name_of", any("renamed-folder" in argv and any(arg.endswith("/tests/name_of.py") for arg in argv)
                            for argv in starts)),
        ] if ran
    ]
    assert unpicked_bodies == []


def test_real_run_sh_runs_only_the_named_check():
    # code-symbol occurs at a word start in one check name, so that check is the only case picked and reported.
    result = _run_with_selector("code-symbol")

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS a code-symbol rg/grep asks CodeGraph first (tests/codegraph-first.sh)"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=code-symbol: only the cases it names run, with the setup steps" in lines
    assert lines[-1] == "== 1 passed, 0 failed"


def test_real_run_sh_deep_selected_check_gets_setup_chain():
    selector = "R-2: a lane's PUSHED goes to the orchestrator"
    result = _run_with_selector(selector)

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS R-2: a lane's PUSHED goes to the orchestrator"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=R-2: a lane's PUSHED goes to the orchestrator: only the cases it names run, with the setup steps" in lines
    assert lines[-1] == "== 1 passed, 0 failed"
