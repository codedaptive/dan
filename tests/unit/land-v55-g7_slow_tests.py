"""G7 slow-test records and follow-up contracts."""
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_g7_slow")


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


@pytest.mark.parametrize("a,b,extra,old,rows", [
    pytest.param(480, 360, {}, True, [{"step": "tests app (app)", "result": "pass", "seconds": 480, "ran": 480, "start": 1767272400.0, "end": 1767272880.0},
                                    {"step": "tests web (web)", "result": "pass", "seconds": 360, "ran": 360, "start": 1767272400.0, "end": 1767272760.0}], id="old-480-360"),
    pytest.param(400, 400, {}, True, [{"step": "tests app (app)", "result": "pass", "seconds": 400, "ran": 400, "start": 1767272400.0, "end": 1767272800.0},
                                    {"step": "tests web (web)", "result": "pass", "seconds": 400, "ran": 400, "start": 1767272400.0, "end": 1767272800.0}], id="old-400-400"),
    # zone-tool's cmd_test starts its clock after queue and lock waits, so a record's seconds is run time.
    pytest.param(400, 400, {"queued": 300}, False, [{"step": "tests app (app)", "result": "pass", "seconds": 400, "ran": 400, "start": 1767272400.0, "end": 1767272800.0},
                                                   {"step": "tests web (web)", "result": "pass", "seconds": 400, "ran": 400, "start": 1767272400.0, "end": 1767272800.0}], id="queued-400"),
])
def test_current_rows_when_no_flag(setup, monkeypatch, tmp_path, a, b, extra, old, rows):
    team, rec, report = setup
    write_record(tmp_path, "a", "app integration", a, **extra)
    write_record(tmp_path, "b", "one web CLASS=land", b, **extra)
    if old:
        write_record(tmp_path, "old", "app integration", 900, time="2026-01-01T11:59:59+00:00")
    slow_flag = Mock(return_value=None)
    monkeypatch.setattr(cl, "slow_tests_flag", slow_flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    slow_flag.assert_called_once_with(rows)
    team.log.assert_not_called()
    report.assert_not_called()


def test_matching_rows_use_first_step_and_integration_group(setup, monkeypatch, tmp_path):
    team, rec, report = setup
    rec["g7"].append({"step": "tests duplicate (web)", "command": "make DIR=web"})
    write_record(tmp_path, "one", "one web dev", 42, result="FAIL")
    write_record(tmp_path, "wrong-group", "one web dev", 99, group="unit")
    flag = Mock(return_value=None)
    monkeypatch.setattr(cl, "slow_tests_flag", flag)
    cl.g7_slow_tests(team, tmp_path, rec)
    flag.assert_called_once_with([{"step": "tests web (web)", "result": "fail", "seconds": 42, "ran": 42,
                                   "start": 1767272400.0, "end": 1767272442.0}])
    team.log.assert_not_called()
    report.assert_not_called()


BATCH = [{"change_id": "A", "commit": "ca", "zone": "app", "position": "pa"},
         {"change_id": "B", "commit": "cb", "zone": "web", "position": "pb"}]


@pytest.mark.parametrize("error, expected, batch, g7", [
    pytest.param(None, "JSONDecodeError: ", None, "change", id="not-json"),
    pytest.param(PermissionError("denied"), "PermissionError: denied", None, "change", id="unreadable"),
    pytest.param(None, "JSONDecodeError: ", BATCH, "A, B", id="batch-not-json"),
])
def test_bad_record_logs_error_without_raising(setup, monkeypatch, tmp_path, error, expected, batch, g7):
    team, rec, report = setup
    if batch:
        rec = {"batch": batch, "position": "pb", "time": rec["time"], "g7": rec["g7"]}
    (tmp_path / ".test-record-bad.json").write_text("not json")
    if error:
        monkeypatch.setattr(Path, "read_text", Mock(side_effect=error))
    cl.g7_slow_tests(team, tmp_path, rec)
    team.log.assert_called_once()
    row = team.log.call_args.args[0]
    assert {key: row[key] for key in ("time", "g7")} == {"time": "NOW", "g7": g7} and len(row) == 3
    assert row["slow_tests_error"].startswith(expected)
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
