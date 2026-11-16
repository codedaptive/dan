"""Exercise selector wiring through the real shell suite."""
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


def _run_with_selector(selector):
    env = os.environ.copy()
    env.pop("CODETEAM_RIT_SELECTOR", None)
    env.pop("CODETEAM_TEST_GROUP", None)
    env["CODETEAM_RIT_SELECTOR"] = selector
    return subprocess.run(
        ["bash", str(ROOT / "tests" / "run.sh")],
        env=env, capture_output=True, text=True, timeout=600,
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


def test_real_run_sh_runs_only_the_named_check():
    # code-symbol starts one check name at a word boundary, and that check is self-contained.
    result = _run_with_selector("code-symbol")

    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert [line for line in lines if re.match(r"^  (PASS|FAIL) ", line)] == [
        "  PASS a code-symbol rg/grep asks CodeGraph first (tests/codegraph-first.sh)"
    ]
    assert "run.sh: CODETEAM_RIT_SELECTOR=code-symbol: only the cases it names run" in lines
    assert lines[-1] == "== 1 passed, 0 failed"
