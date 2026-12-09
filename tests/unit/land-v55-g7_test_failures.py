"""g7_test_failures: what one failed G7 step failed, by ccjin check and test, from `ccjin status --json`."""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_g7_test_failures")

CCJIN_STEP = ("( export GROUP=integration CODETEAM_TEST_GROUP=integration; /opt/bin/ccjin run --level integration "
              "app/a.py 'cmd pytest'\n)")
STATUS = ["/opt/bin/ccjin", "status", "--level", "integration", "app/a.py", "cmd pytest", "--json"]
TWO_TESTS = json.dumps({"verb": "status", "checks": [
    {"id": "cmd-pytest", "kind": "command", "level": "integration", "verdict": "failed", "receipt": "e8d8",
     "tests": {"passed": 0, "failed": 2, "skipped": 0},
     "failures": [{"name": "t/test_a.py::test_bad", "place": "", "message": "assert 1 == 2"},
                  {"name": "t/test_a.py::test_bad_too", "place": "", "message": "AssertionError"}]},
    {"id": "cmd-lint", "kind": "command", "level": "integration", "verdict": "proven", "failures": []}],
    "problems": [], "partial": False, "exit": 1})
NO_TESTS = json.dumps({"verb": "status", "checks": [
    {"id": "cmd-build", "kind": "command", "level": "integration", "verdict": "broken", "failures": []}],
    "problems": [], "partial": False, "exit": 1})


@pytest.mark.parametrize("command, answer, called, expected", [
    pytest.param(CCJIN_STEP, TWO_TESTS, STATUS,
                 [{"step": "s", "check": "cmd-pytest",
                   "tests": ["t/test_a.py::test_bad", "t/test_a.py::test_bad_too"]}],
                 id="two-failing-tests-one-proven"),
    pytest.param(CCJIN_STEP, NO_TESTS, STATUS, [{"step": "s", "check": "cmd-build", "tests": []}],
                 id="failed-no-named-test"),
    pytest.param("( export GROUP=integration; make zone-test-one DIR=app\n)", TWO_TESTS, None,
                 [{"step": "s", "check": None, "tests": []}], id="not-ccjin"),
    pytest.param(CCJIN_STEP, "error: no receipts\n", STATUS, [{"step": "s", "check": None, "tests": []}],
                 id="answer-not-json"),
    pytest.param(CCJIN_STEP, json.dumps({"checks": [{"id": "cmd-lint", "verdict": "proven", "failures": []}]}),
                 STATUS, [{"step": "s", "check": None, "tests": []}], id="every-check-proven"),
])
def test_g7_test_failures(monkeypatch, command, answer, called, expected):
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(stdout=answer, stderr="", returncode=1)

    monkeypatch.setattr(cl.subprocess, "run", run)
    monkeypatch.setattr(cl, "team_env", lambda team, group: {"GROUP": group})
    folder = Path("/work/jj-integration")

    assert cl.g7_test_failures("TEAM", folder, "s", command) == expected
    assert calls == ([] if called is None else [(called, {"cwd": folder, "env": {"GROUP": "integration"},
                                                          "capture_output": True, "text": True})])


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
