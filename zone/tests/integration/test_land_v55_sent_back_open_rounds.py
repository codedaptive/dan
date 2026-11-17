"""Exercise sent_back_open's rounds and approvals through the real sent-back record readers."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)
loader = importlib.machinery.SourceFileLoader("cl_v55_open_zit", str(ROOT / "bin" / "codeteam-land"))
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
