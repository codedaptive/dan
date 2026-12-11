"""Vitest record reporting in zit_passes with real record files; helpers come from tests/unit/land-v55-zit-passes.py."""
import os
from pathlib import Path
import runpy

import pytest

ROOT = Path(__file__).resolve().parents[3]
_unit = runpy.run_path(str(ROOT / "tests/unit/land-v55-zit-passes.py"))
cl = _unit["cl"]
_team = _unit["_team"]
_steps = _unit["_steps"]
_record = _unit["_record"]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_vitest_failed_record_prints_plain_summaries_and_failing_file(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        (tmp_path / "vitest.log").write_text(
            "\x1b[31m FAIL \x1b[39m src/b.test.ts > math > adds\n"
            "\x1b[2m Test Files \x1b[22m \x1b[31m1 failed\x1b[39m | 1 passed (2)\n"
            "\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)\n")
        _record(tmp_path, "vitest", "vitest suite", "vitest.log", result="FAIL")
        return False, ["FAIL steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is False
    assert capsys.readouterr() == (
        "FAIL steps\n  ran vitest suite:\n"
        "    Test Files  1 failed | 1 passed (2)\n"
        "    Tests  1 failed | 4 passed (5)\n"
        "    failing: src/b.test.ts\n", "")
