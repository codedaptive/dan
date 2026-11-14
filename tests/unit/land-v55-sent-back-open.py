"""Unit contracts for the open sent-back findings view."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_open", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    return SimpleNamespace(v55=True, dir=tmp_path)


def record(team, change="alpha", zone="app", time="2026-11-14T10:00:00-06:00"):
    path = team.dir / "sent-back" / f"{change}.json"
    path.parent.mkdir(exist_ok=True)
    data = {"change_id": change, "commit_id": "commit123456789", "zone": zone,
            "findings": [{"where": "a.py:1", "severity": 2, "what": "broken"}],
            "previous_approval": None}
    if time is not None:
        data["time"] = time
    path.write_text(json.dumps(data))
    return path


def approval(team, change="alpha", approved="2026-11-14T11:00:00-06:00"):
    path = team.dir / "approvals" / f"{change}.json"
    path.parent.mkdir(exist_ok=True)
    data = {"change_id": change, "commit_id": "newcommit", "how": "review", "previous": None}
    if approved is not None:
        data["approved"] = approved
    path.write_text(json.dumps(data))
    return path


def test_no_sent_back_folder_is_empty(team):
    assert cl.sent_back_open(team, None) == []


def test_unapproved_records_sorted_by_change_and_finding_order(team):
    record(team, "zeta", "other")
    path = record(team)
    data = json.loads(path.read_text())
    data["findings"].append({"where": "b.py:2", "severity": 1, "what": "second"})
    path.write_text(json.dumps(data))
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"},
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "b.py:2", "severity": 1, "what": "second", "time": "2026-11-14T10:00:00-06:00"},
        {"change_id": "zeta", "commit_id": "commit123456789", "zone": "other", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"},
    ]


def test_zone_filters_records(team):
    record(team)
    record(team, "zeta", "other")
    assert cl.sent_back_open(team, "app") == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


@pytest.mark.parametrize("approved", ["2026-11-14T11:00:00-06:00", "2026-11-14T10:00:00-06:00", "2026-11-14T16:00:00+00:00"])
def test_approval_at_or_after_resolves_but_earlier_approval_does_not(team, approved):
    record(team)
    approval(team, approved=approved)
    record(team, "zeta", "other")
    approval(team, "zeta", "2026-11-14T09:00:00-06:00")
    assert cl.sent_back_open(team, None) == [
        {"change_id": "zeta", "commit_id": "commit123456789", "zone": "other", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


@pytest.mark.parametrize("bad", [None, "not-a-time", "2026-11-14T10:30:00"])
def test_invalid_approval_time_leaves_record_open(team, bad):
    record(team)
    approval(team, approved=bad)
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


def test_non_json_approval_leaves_record_open(team):
    record(team)
    approval(team).write_text("not json")
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


@pytest.mark.parametrize("bad", [None, "not-a-time", "2026-11-14T10:00:00"])
def test_invalid_record_time_leaves_record_open(team, bad):
    record(team, time=bad)
    approval(team)
    result = cl.sent_back_open(team, None)
    assert len(result) == 1
    assert {k: v for k, v in result[0].items() if k != "time"} == {
        "change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken"}


def test_non_json_sent_back_is_skipped(team):
    record(team)
    record(team, "zeta").write_text("not json")
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
