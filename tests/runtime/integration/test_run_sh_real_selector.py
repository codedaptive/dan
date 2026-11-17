"""Exercise selector wiring through the real shell suite."""
import ast
import os
from pathlib import Path
import re
import subprocess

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


@pytest.mark.parametrize(
    "selector", ["zzz_nomatch_", "rit_"], ids=["no-match", "landing-rit-selector"]
)
def test_real_run_sh_selector_picking_no_case_exits_before_setup(selector):
    """A selector picking no case exits before the shell suite's setup."""
    result = _run_with_selector(selector)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines() == [
        f"run.sh: CODETEAM_RIT_SELECTOR={selector} picks no case; nothing ran",
        "== 0 passed, 0 failed",
    ]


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
