#!/opt/homebrew/bin/python3 -u
"""R-26 (Bob, 2026-11-14): the 15 minutes a landing's tests may take are their run time, not their build-queue wait.
Over it is a flag on the record, a NOTE and one follow-up per zone, closed by --fixes slow#N; never a hold (D463).
The unit tests: fakes for git, notify, the clock and every file. The tests on a temp folder's real files
(slow-tests.json, the results log, the findings lock) are tests/integration/land-slow-tests.py."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("cl_slow", os.environ.get("CODETEAM_LAND", str(ROOT / "bin" / "codeteam-land")))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_at(path):
    return SimpleNamespace(dir=path, manifest="team.toml", zones={"cli": ["bin"], "forge": ["forge"]},
                           m={"assistants": [{"name": "Designer", "role": "designer"}]},
                           c=lambda key, default: "Orchestrator", notify=Mock(), log=Mock(),
                           save_wo=Mock(), repo=path, integration="integration")


def flag():
    return {"total_s": 960.0, "limit_s": 900, "steps": [
        {"step": "tests cli (bin)", "run_s": 600.0, "queued_s": 200.0},
        {"step": "unit tests (tests/unit)", "run_s": 360.0, "queued_s": 0.0}]}


def rows():
    return [{"step": "tests cli (bin)", "result": "pass", "seconds": 800.0, "queued": 200},
            {"step": "unit tests (tests/unit)", "result": "pass", "seconds": 360.0}]


def test_step_run_seconds():
    assert cl.step_run_seconds({"seconds": 10.0}) == 10.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": None}) == 10.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": 3.0}) == 7.0
    assert cl.step_run_seconds({"seconds": 10.0, "queued": 11.0}) == 0.0


def test_is_test_step():
    for name in ("tests cli (bin)", "tests forge (its lane's test)", "unit tests (tests/unit)",
                 "integration tests (tests/integration)"):
        assert cl.is_test_step(name), name
    for name in ("type check", "repo gates", "compile cli (bin)", "committed lock files current"):
        assert not cl.is_test_step(name), name


def test_step_owner():
    team = team_at(Path("/unused"))
    with patch.object(cl, "zone_of_file", side_effect=lambda team, folder: {"bin": "cli"}.get(folder)):
        assert cl.step_owner(team, "tests cli (bin)") == "cli"
        assert cl.step_owner(team, "unit tests (bin)") == "cli"
        assert cl.step_owner(team, "unit tests (tests/unit)") == "orc"


def test_slow_tests_threshold_and_queue_exclusion():
    assert cl.slow_tests_flag([{"step": "tests cli (bin)", "seconds": 900.0}]) is None
    assert cl.slow_tests_flag([{"step": "tests cli (bin)", "seconds": 1000.0, "queued": 200}]) is None
    assert cl.slow_tests_flag([{"step": "type check", "seconds": 2000}]) is None
    assert cl.slow_tests_flag([{"name": "tests cli (bin)", "seconds": 900.1}]) == {
        "total_s": 900.1, "limit_s": 900,
        "steps": [{"step": "tests cli (bin)", "run_s": 900.1, "queued_s": 0.0}]}


def test_slow_tests_flag_orders_and_records_all_test_steps():
    assert cl.slow_tests_flag([rows()[1], {"step": "repo gates", "seconds": 5000}, rows()[0]]) == flag()


def test_slow_tests_flag_preserves_input_order_for_ties():
    assert cl.slow_tests_flag([
        {"step": "tests forge (forge)", "seconds": 500.0},
        {"step": "tests cli (bin)", "seconds": 500.0},
    ]) == {"total_s": 1000.0, "limit_s": 900, "steps": [
        {"step": "tests forge (forge)", "run_s": 500.0, "queued_s": 0.0},
        {"step": "tests cli (bin)", "run_s": 500.0, "queued_s": 0.0},
    ]}


def test_a_new_land_attempt_drops_the_last_attempts_flag():
    # R-26: a flag describes one attempt's Stage 2; a later attempt that fails must not keep an earlier one's flag.
    saved = {}
    team = SimpleNamespace(wo=lambda wo: {"wo": wo, "tree": "t", "slow_tests": {"old": True}},
                           save_wo=lambda rec: saved.update({rec["wo"]: dict(rec)}))
    with patch.object(cl, "entry_path", return_value=None), patch.object(cl, "put_back_set_merge"), \
            patch.object(cl, "check_work_order", side_effect=SystemExit(3)):
        try:
            cl.checked_members(team, ["w1"])
        except SystemExit:
            pass
    assert saved == {"w1": {"wo": "w1", "tree": "t", "stage2": []}}


def test_cmd_wo_tag_prints_slow_fixes():
    team = team_at(Path("/unused")); rec = {"wo": "w1", "fixes": ["w1#1"], "slow_fixes": ["slow#1"]}; team.wo = Mock(return_value=rec)
    output = io.StringIO()
    with patch.object(cl, "tag_wo"), contextlib.redirect_stdout(output):
        cl.cmd_wo_tag(team, SimpleNamespace(wo="w1", feature=None, fixes=[]))
    assert output.getvalue() == "w1: feature w1; fixes w1#1, slow#1\n"


def test_bookkeeping_survives_a_close_error():
    team = team_at(Path("/unused"))
    with patch.object(cl, "docs_pass"), patch.object(cl, "now", return_value="NOW"), \
            patch.object(cl, "close_slow_followups", side_effect=OSError("disk")):
        cl.member_bookkeeping(team, {"wo": "w1", "slow_fixes": ["slow#1"]}, {"recheck": False})
    assert team.log.call_args_list == [call({"time": "NOW", "wos": ["w1"], "slow_tests_error": "OSError: disk"})]


def test_report_slow_tests_uses_requested_text_for_opened_followup(monkeypatch):
    team = team_at(Path("/unused"))
    entry = {"id": "slow#3", "zone": "cli"}
    request = Mock(return_value="TEXT")
    monkeypatch.setattr(cl, "open_slow_followup", Mock(return_value=(entry, True)))
    monkeypatch.setattr(cl, "now", Mock(return_value="NOW"))
    monkeypatch.setattr(cl, "slow_tests_note", Mock(return_value="NOTE TEXT"))
    cl.report_slow_tests(team, flag(), "zit zone/cli", "G4", {"wo": "zone/cli"}, request=request)
    request.assert_called_once_with(team, entry)
    assert team.notify.call_args_list == [call("Coord-cli", "REQUEST", "TEXT"),
                                          call("Orchestrator", "NOTE", "NOTE TEXT")]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
