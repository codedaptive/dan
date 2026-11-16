"""Contracts for reading all sent-back records."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_records_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path):
    return SimpleNamespace(v55=True, dir=tmp_path)


def test_missing_directory_returns_empty(team):
    assert cl.sent_back_records(team) == []
    assert not (team.dir / "sent-back").exists()


def test_records_in_filename_order_include_approved_and_preserve_fields(team):
    folder = team.dir / "sent-back"
    folder.mkdir()
    (folder / "a.json").write_text(json.dumps({"change_id": "z", "commit_id": "one", "zone": "app", "findings": [], "extra": [1]}))
    (folder / "z.json").write_text(json.dumps({"change_id": "a", "commit_id": "two", "zone": "cli", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a:1", "severity": None, "what": "x"}]}))
    approvals = team.dir / "approvals"
    approvals.mkdir()
    (approvals / "a.json").write_text(json.dumps({"approved": "2026-11-16T10:00:00-06:00"}))
    assert cl.sent_back_records(team) == [
        {"change_id": "z", "commit_id": "one", "zone": "app", "findings": [], "extra": [1]},
        {"change_id": "a", "commit_id": "two", "zone": "cli", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a:1", "severity": None, "what": "x"}]},
    ]


@pytest.mark.parametrize("bad", [
    [], None, 7,
    {}, {"change_id": 7, "commit_id": "c", "zone": "z", "findings": []},
    {"change_id": "a", "commit_id": None, "zone": "z", "findings": []},
    {"change_id": "a", "commit_id": "c", "zone": 1, "findings": []},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": {}},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": ["bad"]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": "x", "what": "x"}]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": 1, "severity": 2, "what": "x"}]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": "x", "severity": 2, "what": 1}]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": "ok", "severity": 2, "what": "ok"}, {"where": "bad", "severity": 2}]},
])
def test_malformed_record_is_skipped_whole(team, bad):
    folder = team.dir / "sent-back"
    folder.mkdir()
    (folder / "a.json").write_text(json.dumps({"change_id": "good", "commit_id": "c", "zone": "z", "findings": []}))
    (folder / "bad.json").write_text(json.dumps(bad))
    assert cl.sent_back_records(team) == [{"change_id": "good", "commit_id": "c", "zone": "z", "findings": []}]


def test_non_json_and_unreadable_entries_are_skipped(team):
    folder = team.dir / "sent-back"
    folder.mkdir()
    (folder / "good.json").write_text('{"change_id":"a","commit_id":"b","zone":"z","findings":[]}')
    (folder / "invalid.json").write_text("not json")
    (folder / "unreadable.json").mkdir()
    assert cl.sent_back_records(team) == [{"change_id": "a", "commit_id": "b", "zone": "z", "findings": []}]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
