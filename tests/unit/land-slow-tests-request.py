#!/opt/homebrew/bin/python3 -u
"""report_slow_tests' `request` keyword (wo-zone-v55-slow-tests): the zone's REQUEST text when a follow-up is opened
is request(team, entry), so v5.5's zit can ask for the fix in the zone's next squash (slow_squash_request). Kept apart
from tests/unit/land-slow-tests.py, which is production's file verbatim (S-12). Unit test (rule 11): the follow-up
store, the clock and the NOTE text are faked."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("cl_slow_request",
                                              os.environ.get("CODETEAM_LAND", str(ROOT / "bin" / "codeteam-land")))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team():
    return SimpleNamespace(dir=Path("/unused"), manifest="team.toml", zones={"cli": ["bin"]},
                           c=lambda key, default: "Orchestrator", notify=Mock(), log=Mock())


def flag():
    return {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0}]}


def test_report_slow_tests_uses_requested_text_for_opened_followup(monkeypatch):
    t = team()
    entry = {"id": "slow#3", "zone": "cli"}
    request = Mock(return_value="TEXT")
    monkeypatch.setattr(cl, "open_slow_followup", Mock(return_value=(entry, True)))
    monkeypatch.setattr(cl, "now", Mock(return_value="NOW"))
    monkeypatch.setattr(cl, "slow_tests_note", Mock(return_value="NOTE TEXT"))
    cl.report_slow_tests(t, flag(), "zit zone/cli", "G4", {"wo": "zone/cli"}, request=request)
    request.assert_called_once_with(t, entry)
    assert t.notify.call_args_list == [call("Coord-cli", "REQUEST", "TEXT"),
                                       call("Orchestrator", "NOTE", "NOTE TEXT")]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
