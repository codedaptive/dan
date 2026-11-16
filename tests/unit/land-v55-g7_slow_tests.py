"""G7 slow-test records and follow-up contracts."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_g7_slow", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(log=Mock())
    report = Mock()
    monkeypatch.setattr(cl, "report_slow_tests", report)
    monkeypatch.setattr(cl, "now", Mock(return_value="NOW"))
    rec = {"change_id": "change", "commit": "commit", "zone": "app", "time": "2026-01-01T12:00:00+00:00",
           "g7": [{"step": "tests app (app)", "command": "zone-tool job --key 'app integration'"},
                  {"step": "tests web (web)", "command": "make zone-test-one DIR=web"}]}
    return team, rec, report


def write_record(folder, suffix, key, seconds, time="2026-01-01T13:00:00+00:00", group="integration", result="PASS", **extra):
    (folder / f".test-record-{suffix}.json").write_text(json.dumps({"key": key, "group": group, "time": time, "seconds": seconds, "result": result, **extra}))


def test_current_rows_and_returned_flag_are_logged_and_reported(setup, monkeypatch, tmp_path):
    team, rec, report = setup
    write_record(tmp_path, "a", "app integration", 600)
    write_record(tmp_path, "b", "one web CLASS=land", 360)
    write_record(tmp_path, "old", "app integration", 900, time="2026-01-01T11:59:59+00:00")
    flag = {"total_s": 1234, "limit_s": 987, "steps": [{"step": "fake", "run_s": 1234, "queued_s": 7}]}
    slow_flag = Mock(return_value=flag)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    slow_flag.assert_called_once_with([
        {"step": "tests app (app)", "result": "pass", "seconds": 600, "ran": 600},
        {"step": "tests web (web)", "result": "pass", "seconds": 360, "ran": 360},
    ])
    team.log.assert_called_once_with({"time": "NOW", "g7": "change", "commit": "commit", "slow_tests": flag})
    report.assert_called_once_with(team, flag, "g7 change", "G7", {"wo": "zone/app", "stage": "G7", "commit": "commit"}, request=cl.slow_squash_request)


@pytest.mark.parametrize("a,b,rows", [
    (480, 360, [{"step": "tests app (app)", "result": "pass", "seconds": 480, "ran": 480},
                {"step": "tests web (web)", "result": "pass", "seconds": 360, "ran": 360}]),
    (400, 400, [{"step": "tests app (app)", "result": "pass", "seconds": 400, "ran": 400},
                {"step": "tests web (web)", "result": "pass", "seconds": 400, "ran": 400}]),
])
def test_current_rows_exclude_old_records_when_no_flag(setup, monkeypatch, tmp_path, a, b, rows):
    team, rec, report = setup
    write_record(tmp_path, "a", "app integration", a)
    write_record(tmp_path, "b", "one web CLASS=land", b)
    write_record(tmp_path, "old", "app integration", 900, time="2026-01-01T11:59:59+00:00")
    slow_flag = Mock(return_value=None)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    slow_flag.assert_called_once_with(rows)
    team.log.assert_not_called()
    report.assert_not_called()


def test_queued_records_carry_400_seconds_unchanged_when_no_flag(setup, monkeypatch, tmp_path):
    team, rec, report = setup
    write_record(tmp_path, "a", "app integration", 400, queued=300)
    write_record(tmp_path, "b", "one web CLASS=land", 400, queued=300)
    slow_flag = Mock(return_value=None)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    slow_flag.assert_called_once_with([
        {"step": "tests app (app)", "result": "pass", "seconds": 400, "ran": 400},
        {"step": "tests web (web)", "result": "pass", "seconds": 400, "ran": 400},
    ])
    team.log.assert_not_called()
    report.assert_not_called()


def test_queued_records_carry_500_seconds_unchanged_and_report_flag(setup, monkeypatch, tmp_path):
    """zone-tool's cmd_test starts its clock after queue and lock waits, so record seconds is run time."""
    team, rec, report = setup
    write_record(tmp_path, "a", "app integration", 500, queued=300)
    write_record(tmp_path, "b", "one web CLASS=land", 500, queued=300)
    flag = {"total_s": 2222, "limit_s": 999, "steps": [{"step": "fake", "run_s": 2222, "queued_s": 8}]}
    slow_flag = Mock(return_value=flag)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    slow_flag.assert_called_once_with([
        {"step": "tests app (app)", "result": "pass", "seconds": 500, "ran": 500},
        {"step": "tests web (web)", "result": "pass", "seconds": 500, "ran": 500},
    ])
    report.assert_called_once_with(team, flag, "g7 change", "G7", {"wo": "zone/app", "stage": "G7", "commit": "commit"}, request=cl.slow_squash_request)
    team.log.assert_called_once_with({"time": "NOW", "g7": "change", "commit": "commit", "slow_tests": flag})


def test_matching_rows_use_first_step_and_integration_group(setup, monkeypatch, tmp_path):
    team, rec, report = setup
    rec["g7"].append({"step": "tests duplicate (web)", "command": "make DIR=web"})
    write_record(tmp_path, "one", "one web dev", 42, result="FAIL")
    write_record(tmp_path, "wrong-group", "one web dev", 99, group="unit")
    flag = Mock(return_value=None)
    monkeypatch.setattr(cl, "slow_tests_flag", flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    flag.assert_called_once_with([{"step": "tests web (web)", "result": "fail", "seconds": 42, "ran": 42}])
    team.log.assert_not_called()
    report.assert_not_called()


def test_bad_record_logs_error_without_raising(setup, tmp_path):
    team, rec, report = setup
    (tmp_path / ".test-record-bad.json").write_text("not json")
    cl.g7_slow_tests(team, tmp_path, rec)
    assert team.log.call_count == 1
    row = team.log.call_args.args[0]
    assert row["time"] == "NOW" and row["g7"] == "change"
    assert row["slow_tests_error"].startswith("JSONDecodeError: ")
    report.assert_not_called()


def test_unreadable_record_logs_error_without_raising(setup, monkeypatch, tmp_path):
    team, rec, report = setup
    (tmp_path / ".test-record-unreadable.json").touch()
    monkeypatch.setattr(Path, "read_text", Mock(side_effect=PermissionError("denied")))
    cl.g7_slow_tests(team, tmp_path, rec)
    team.log.assert_called_once_with({"time": "NOW", "g7": "change", "slow_tests_error": "PermissionError: denied"})
    report.assert_not_called()


def test_no_g7_does_nothing(setup, tmp_path):
    team, rec, report = setup
    del rec["g7"]
    (tmp_path / ".test-record-bad.json").write_text("not json")
    cl.g7_slow_tests(team, tmp_path, rec)
    team.log.assert_not_called()
    report.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
