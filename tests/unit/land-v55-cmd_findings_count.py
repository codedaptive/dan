"""Contracts for the findings-count command without the CLI parser."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_cmd_counts_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path):
    return SimpleNamespace(v55=True, dir=tmp_path)


def args(zone=None, until=None, json=False):
    return SimpleNamespace(zone=zone, until=until, json=json)


def example(team):
    findings = team.dir / "findings"
    findings.mkdir()
    (findings / "feature.json").write_text(json.dumps([
        {"kind": "comment", "by": "Kong", "what": "Reason: comment-false. x", "zone": "app", "time": "2026-11-16T11:40:00-06:00", "state": "closed"},
        {"kind": "test", "by": "Nagatha", "what": "no tag", "zone": "app", "time": "2026-11-16T11:50:00-06:00", "state": "dropped"},
        {"kind": "comment", "by": "Kong", "what": "Reason: code-wrong. y", "zone": "cli", "time": "2026-11-16T10:00:00-06:00", "state": "open"},
    ]))
    (findings / "bad.json").write_text("not json")
    sent = team.dir / "sent-back"
    sent.mkdir()
    (sent / "a.json").write_text(json.dumps({"change_id": "a", "commit_id": "c", "zone": "app", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a.py:1", "severity": 3, "what": "Reason: comment-false. z"}]}))
    approvals = team.dir / "approvals"
    approvals.mkdir()
    (approvals / "a.json").write_text('{"approved":"2026-11-16T10:00:00-06:00"}')


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None for p in root.rglob("*")}


@pytest.mark.parametrize("v55", [True, False])
def test_text_counts_all_states_even_when_v55_disabled(team, capsys, v55):
    team.v55 = v55
    example(team)
    before = snapshot(team.dir)
    cl.cmd_findings_count(team, args())
    assert capsys.readouterr().out == ("findings 4: land/findings 3, sent-back 1\n"
        "by kind: comment 2, (none) 1, test 1\n"
        "by Reason: comment-false 2, (none) 1, code-wrong 1\n"
        "by raiser: Kong 3, Nagatha 1\n")
    assert snapshot(team.dir) == before


def test_json_output_exactly_formatted(team, capsys):
    example(team)
    cl.cmd_findings_count(team, args(json=True))
    assert capsys.readouterr().out == ('{\n "total": 4,\n "findings": 3,\n "sent_back": 1,\n'
        ' "kind": {\n  "comment": 2,\n  "(none)": 1,\n  "test": 1\n },\n'
        ' "reason": {\n  "comment-false": 2,\n  "(none)": 1,\n  "code-wrong": 1\n },\n'
        ' "by": {\n  "Kong": 3,\n  "Nagatha": 1\n }\n}\n')


def test_zone_filters_both_record_types(team, capsys):
    example(team)
    cl.cmd_findings_count(team, args(zone="app"))
    assert capsys.readouterr().out == ("findings 3: land/findings 2, sent-back 1\n"
        "by kind: (none) 1, comment 1, test 1\n"
        "by Reason: comment-false 2, (none) 1\n"
        "by raiser: Kong 2, Nagatha 1\n")


def test_until_filters_both_types_inclusively_by_offset(team, capsys):
    example(team)
    cl.cmd_findings_count(team, args(until="2026-11-16T17:40:00+00:00"))
    assert capsys.readouterr().out == ("findings 3: land/findings 2, sent-back 1\n"
        "by kind: comment 2, (none) 1\n"
        "by Reason: comment-false 2, code-wrong 1\n"
        "by raiser: Kong 3\n")


def test_until_worked_example(team, capsys):
    example(team)
    cl.cmd_findings_count(team, args(until="2026-11-16T11:46-06:00"))
    assert capsys.readouterr().out == ("findings 3: land/findings 2, sent-back 1\n"
        "by kind: comment 2, (none) 1\n"
        "by Reason: comment-false 2, code-wrong 1\n"
        "by raiser: Kong 3\n")


def test_until_excludes_missing_and_invalid_record_times(team, capsys):
    example(team)
    (team.dir / "findings" / "missing.json").write_text(json.dumps([
        {"kind": "bug", "by": "X", "what": "x"},
        {"kind": "bug", "by": "X", "what": "x", "time": "bad"},
    ]))
    (team.dir / "sent-back" / "bad-time.json").write_text(json.dumps({"change_id": "b", "commit_id": "c", "zone": "app", "time": "bad", "findings": [{"where": "x", "severity": 1, "what": "x"}]}))
    (team.dir / "sent-back" / "no-time.json").write_text(json.dumps({"change_id": "c", "commit_id": "c", "zone": "app", "findings": [{"where": "x", "severity": 1, "what": "x"}]}))
    cl.cmd_findings_count(team, args(until="2026-11-16T11:46-06:00"))
    assert capsys.readouterr().out == ("findings 3: land/findings 2, sent-back 1\n"
        "by kind: comment 2, (none) 1\n"
        "by Reason: comment-false 2, code-wrong 1\n"
        "by raiser: Kong 3\n")


@pytest.fixture
def tz_gmt_minus_6(monkeypatch):
    """The process time zone pinned to UTC-06:00 (POSIX "Etc/GMT+6"), restored after the test."""
    monkeypatch.setenv("TZ", "Etc/GMT+6")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_naive_until_is_local_time(team, capsys, tz_gmt_minus_6):
    (team.dir / "findings").mkdir()
    (team.dir / "findings" / "f.json").write_text(json.dumps([
        {"kind": "test", "by": "Kong", "what": "x", "time": "2026-11-16T11:46:00-06:00"},
        {"kind": "bug", "by": "Nagatha", "what": "x", "time": "2026-11-16T11:47:00-06:00"},
    ]))
    cl.cmd_findings_count(team, args(until="2026-11-16T11:46"))
    assert capsys.readouterr().out == "findings 1: land/findings 1, sent-back 0\nby kind: test 1\nby Reason: (none) 1\nby raiser: Kong 1\n"


def test_invalid_until_exits_with_value(team, capsys):
    with pytest.raises(SystemExit):
        cl.cmd_findings_count(team, args(until="not-a-time"))
    stderr = capsys.readouterr().err
    assert "findings-count: --until" in stderr
    assert "not-a-time" in stderr


def test_empty_output_and_no_created_folder(team, capsys):
    before = snapshot(team.dir)
    cl.cmd_findings_count(team, args())
    assert capsys.readouterr().out == "no findings\n"
    assert snapshot(team.dir) == before
    assert not (team.dir / "sent-back").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
