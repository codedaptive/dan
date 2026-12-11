"""fresh_failed_receipts: which checks run fresh, by receipt verdict, with and without not_proven."""
import importlib
import json
import shlex
from pathlib import Path
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_fresh_failed_receipts")
CCJIN = "/opt/bin/ccjin"


@pytest.mark.parametrize("command", [
    pytest.param(shlex.join([CCJIN, "run", "X"]), id="g4"),
    pytest.param(f"( export GROUP=integration CODETEAM_TEST_GROUP=integration; {CCJIN} run "
                 "--level integration X\n)", id="g7"),
])
@pytest.mark.parametrize("verdict,flaky_ok,not_proven,expected", [
    pytest.param("failed", False, False, [[CCJIN, "run", "--fresh", "X"]], id="failed"),
    pytest.param("broken", False, False, [[CCJIN, "run", "--fresh", "X"]], id="broken"),
    pytest.param("flaky", False, False, [[CCJIN, "run", "--fresh", "X"]], id="flaky-uncounted"),
    pytest.param("flaky", True, False, [], id="flaky-counted"),
    pytest.param("proven", False, False, [], id="proven"),
    pytest.param("failed", False, True, [[CCJIN, "run", "--fresh", "X"]], id="failed-fresh"),
    pytest.param("broken", False, True, [[CCJIN, "run", "--fresh", "X"]], id="broken-fresh"),
    pytest.param("flaky", False, True, [[CCJIN, "run", "--fresh", "X"]], id="flaky-uncounted-fresh"),
    pytest.param("flaky", True, True, [[CCJIN, "run", "--fresh", "X"]], id="flaky-counted-fresh"),
    pytest.param("proven", False, True, [], id="proven-fresh"),
])
def test_fresh_failed_receipts(monkeypatch, command, verdict, flaky_ok, not_proven, expected):
    calls = []

    def run(args, **kwargs):
        if args[1:3] == ["run", "--fresh"]:
            calls.append(args)
        probe = args == [CCJIN, "status", "X", "--json"]
        return SimpleNamespace(stdout=json.dumps({"checks": [{"id": "X", "verdict": verdict}]}),
                               returncode=7 if probe and not flaky_ok else 0)

    monkeypatch.setattr(cl.subprocess, "run", run)
    monkeypatch.setattr(cl, "team_env", lambda team, group: {"GROUP": group})
    kwargs = {"not_proven": True} if not_proven else {}
    cl.fresh_failed_receipts("TEAM", Path("/work"), [("step", command)], **kwargs)
    assert calls == expected
