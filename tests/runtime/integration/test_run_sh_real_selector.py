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


# picks() uses a literal word-start substring; "a lane" selects six cases, from
# the session-link check (run.sh:169, which needs the init step at :146) through
# the deep R-2 chain (:631) to a General-message check (:670), without selecting
# the sentinel bodies.
SELECTOR = "a lane"


@pytest.fixture(scope="module")
def shared_run(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("shared-selector")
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
        SELECTOR, {"PYTHONPATH": pythonpath, "CASE_PY_LOG": str(log_path)}
    )
    starts = [ast.literal_eval(line) for line in log_path.read_text().splitlines()]
    return result, starts


def test_real_run_sh_shared_run_only_named_cases_are_reported(shared_run):
    result, _ = shared_run
    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stdout + result.stderr
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS session link in a lane folder",
        "  PASS a lane can own several paths",
        "  PASS lane cap: a lane with unread mail is never swapped out",
        "  PASS push-up tells a lane that awaits the feature",
        "  PASS R-2: a lane's PUSHED goes to the orchestrator",
        "  PASS a General message for all does not reach a lane",
    ]
    assert lines[-1] == "== 6 passed, 0 failed"


def test_real_run_sh_shared_run_selector_decision_and_setup(shared_run):
    result, starts = shared_run
    assert "run.sh: CODETEAM_RIT_SELECTOR=a lane: only the cases it names run, with the setup steps" in result.stdout.splitlines()
    assert any(any(arg.endswith("/picks_a_case.py") for arg in argv) for argv in starts)


def test_real_run_sh_shared_run_setup_chain_passes(shared_run):
    result, _ = shared_run
    lines = result.stdout.splitlines()
    assert "  PASS R-2: a lane's PUSHED goes to the orchestrator" in lines
    assert "  PASS push-up tells a lane that awaits the feature" in lines
    assert "  PASS session link in a lane folder" in lines


def test_real_run_sh_shared_run_unpicked_bodies_do_not_start(shared_run):
    _, starts = shared_run
    # These match bodies of checks "a lane" does not pick (run.sh:337-349,
    # :381, :717); this holds only while no picked case runs those bodies.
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
