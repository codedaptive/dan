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


def open_without_shape_error(team, zone=None):
    try:
        return cl.sent_back_open(team, zone)
    except (KeyError, TypeError, AttributeError, OSError) as exc:
        pytest.fail(f"sent_back_open raised {type(exc).__name__}: {exc}")


def assert_good_record_only(team, zone=None):
    assert open_without_shape_error(team, zone) == [
        {"change_id": "alpha", "commit_id": "commit123456789", "zone": "app", "where": "a.py:1", "severity": 2, "what": "broken", "time": "2026-11-14T10:00:00-06:00"}]


def test_unreadable_sent_back_is_skipped(team):
    record(team)
    (team.dir / "sent-back" / "zeta.json").mkdir()
    assert_good_record_only(team)


@pytest.mark.parametrize("bad", [[], 7, "bad", None], ids=["list", "number", "string", "null"])
def test_non_object_record_skipped_whole(team, bad):
    record(team)
    record(team, "zeta").write_text(json.dumps(bad))
    assert_good_record_only(team)


@pytest.mark.parametrize("missing", ["change_id", "commit_id", "zone", "findings"])
def test_record_missing_required_key_skipped_whole(team, missing):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    del data[missing]
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


@pytest.mark.parametrize("bad", ["bad", {"where": "a.py:1"}], ids=["string", "object"])
def test_non_list_findings_skipped_whole(team, bad):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    data["findings"] = bad
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


def test_non_object_finding_skips_whole_record(team):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    data["findings"].append("bad")
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


@pytest.mark.parametrize("missing", ["where", "severity", "what"])
def test_finding_missing_required_key_skips_whole_record(team, missing):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    data["findings"].append({"where": "b.py:2", "severity": 1, "what": "second"})
    del data["findings"][1][missing]
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


@pytest.mark.parametrize("bad", [None, 7], ids=["null", "number"])
def test_non_string_change_id_skipped_whole(team, bad):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    data["change_id"] = bad
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


@pytest.mark.parametrize("field", ["commit_id", "zone", "where", "what"])
def test_non_string_field_skips_whole_record(team, field):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    if field in ("where", "what"):
        data["findings"].append({"where": "b.py:2", "severity": 1, "what": "second"})
        data["findings"][1][field] = 7
    else:
        data[field] = 7
    path.write_text(json.dumps(data))
    assert_good_record_only(team)


def test_bad_record_skipped_with_zone_filter(team):
    record(team)
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    del data["findings"][0]["what"]
    path.write_text(json.dumps(data))
    assert_good_record_only(team, "app")


def test_bad_record_alone_is_empty(team):
    path = record(team, "zeta")
    data = json.loads(path.read_text())
    del data["findings"][0]["severity"]
    path.write_text(json.dumps(data))
    assert open_without_shape_error(team) == []


def round_record(team, previous_approval=None):
    path = record(team)
    path.write_text(json.dumps({
        "change_id": "alpha", "commit_id": "c2", "zone": "app",
        "time": "2026-11-14T10:00:00-06:00", "previous_approval": previous_approval,
        "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
        "earlier": [{"commit_id": "c1", "zone": "cli", "time": "2026-11-14T09:00:00-06:00",
                     "previous_approval": None,
                     "findings": [{"where": "a:1", "severity": 2, "what": "first"}]}],
    }))


def test_unapproved_rounds_list_own_findings_in_order(team):
    round_record(team)
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "c1", "zone": "cli", "where": "a:1", "severity": 2, "what": "first", "time": "2026-11-14T09:00:00-06:00"},
        {"change_id": "alpha", "commit_id": "c2", "zone": "app", "where": "b:2", "severity": 1, "what": "second", "time": "2026-11-14T10:00:00-06:00"},
    ]
    assert cl.sent_back_open(team, "cli") == [
        {"change_id": "alpha", "commit_id": "c1", "zone": "cli", "where": "a:1", "severity": 2, "what": "first", "time": "2026-11-14T09:00:00-06:00"},
    ]


def test_later_round_previous_approval_closes_earlier_round(team):
    round_record(team, previous_approval="approved-commit")
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "c2", "zone": "app", "where": "b:2", "severity": 1, "what": "second", "time": "2026-11-14T10:00:00-06:00"},
    ]
    assert cl.sent_back_open(team, "cli") == []


def test_intermediate_approval_closes_only_preceding_rounds(team):
    round_record(team, previous_approval="approved-commit")
    path = team.dir / "sent-back" / "alpha.json"
    data = json.loads(path.read_text())
    data["earlier"].append({"commit_id": "c2", "zone": "app", "time": "2026-11-14T10:00:00-06:00",
                            "previous_approval": "approved-commit",
                            "findings": [{"where": "b:2", "severity": 1, "what": "second"}]})
    data.update({"commit_id": "c3", "time": "2026-11-14T11:00:00-06:00", "previous_approval": None,
                 "findings": [{"where": "c:3", "severity": 3, "what": "third"}]})
    path.write_text(json.dumps(data))
    assert cl.sent_back_open(team, None) == [
        {"change_id": "alpha", "commit_id": "c2", "zone": "app", "where": "b:2", "severity": 1, "what": "second", "time": "2026-11-14T10:00:00-06:00"},
        {"change_id": "alpha", "commit_id": "c3", "zone": "app", "where": "c:3", "severity": 3, "what": "third", "time": "2026-11-14T11:00:00-06:00"},
    ]


def test_current_approval_closes_both_rounds(team):
    round_record(team)
    approval(team, approved="2026-11-14T11:00:00-06:00")
    assert cl.sent_back_open(team, None) == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
