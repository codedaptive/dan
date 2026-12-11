"""Unit contracts for the open sent-back findings view."""
import importlib
import json
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_open")


@pytest.fixture
def team(tmp_path, monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected command")))
    # Unit tests fake sent_back_record because it lives in another file (rule 11).
    monkeypatch.setattr(cl, "sent_back_record", Mock(side_effect=AssertionError("real sent_back_record reached")))
    # sent_back_records lives in another file too: it returns the rounds record() adds, in call order.
    monkeypatch.setattr(cl, "sent_back_records", Mock(return_value=[]))
    return SimpleNamespace(v55=True, dir=tmp_path)


def record(team, change="alpha", zone="app", time="2026-11-14T10:00:00-06:00"):
    """The round sent_back_records yields for a record without "earlier": the record itself."""
    data = {"change_id": change, "commit_id": "commit123456789", "zone": zone,
            "findings": [{"where": "a.py:1", "severity": 2, "what": "broken"}],
            "previous_approval": None}
    if time is not None:
        data["time"] = time
    cl.sent_back_records.return_value.append(data)
    return data


def approval(team, zone="app", approved="2026-11-14T11:00:00-06:00"):
    """The zone's approval as save_approval writes it: approvals/<commit>.json naming the zone."""
    commit = f"{zone}commit"
    path = team.dir / "approvals" / f"{commit}.json"
    path.parent.mkdir(exist_ok=True)
    data = {"commit_id": commit, "zone": zone, "how": "review", "previous": None}
    if approved is not None:
        data["approved"] = approved
    path.write_text(json.dumps(data))
    return path


def test_no_sent_back_folder_is_empty(team):
    assert cl.sent_back_open(team, None) == []


def test_unapproved_records_sorted_by_change_and_finding_order(team):
    record(team, "zeta", "other")
    data = record(team)
    data["findings"].append({"where": "b.py:2", "severity": 1, "what": "second"})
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
    approval(team, "other", "2026-11-14T09:00:00-06:00")
    assert cl.sent_back_open(team, None) == [
        {"change_id": "zeta", "commit_id": "commit123456789", "zone": "other", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


@pytest.mark.parametrize("zone, published, approved, listed", [
    pytest.param("app", False, "2026-11-14T11:00:00-06:00", False, id="zone-approval-after"),
    pytest.param("app", True, "2026-11-14T11:00:00-06:00", False, id="published-zone-approval-after"),
    pytest.param("app", False, "2026-11-14T09:00:00-06:00", True, id="zone-approval-before"),
    pytest.param("other", False, "2026-11-14T11:00:00-06:00", True, id="other-zone"),
])
def test_approval_of_the_rounds_zone_resolves_it(team, zone, published, approved, listed):
    record(team)
    path = team.dir / "approvals" / "approvedcommit.json"
    path.parent.mkdir()
    path.write_text(json.dumps({"commit_id": "approvedcommit", "zone": zone, "approved": approved, "how": "review",
                                "previous": None, **({"published": True} if published else {})}))
    assert cl.sent_back_open(team, None) == ([
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]
        if listed else [])


@pytest.mark.parametrize("bad, non_json", [
    pytest.param(None, False, id="missing-time"),
    pytest.param("not-a-time", False, id="invalid-time"),
    pytest.param("2026-11-14T10:30:00", False, id="naive-time"),
    pytest.param("2026-11-14T11:00:00-06:00", True, id="non-json"),
])
def test_invalid_approval_leaves_record_open(team, bad, non_json):
    record(team)
    path = approval(team, approved=bad)
    if non_json:
        path.write_text("not json")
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



if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
