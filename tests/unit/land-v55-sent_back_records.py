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


def test_rounds_are_flattened_oldest_first_with_record_change_id(team):
    folder = team.dir / "sent-back"
    folder.mkdir()
    (folder / "different-filename.json").write_text(json.dumps({
        "change_id": "alpha", "commit_id": "c2", "zone": "app", "time": "t2",
        "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
        "previous_approval": None, "extra": [1],
        "earlier": [{"commit_id": "c1", "zone": "cli", "time": "t1",
                     "findings": [{"where": "a:1", "severity": 2, "what": "first"}],
                     "previous_approval": "approved"}],
    }))
    assert cl.sent_back_records(team) == [
        {"change_id": "alpha", "commit_id": "c1", "zone": "cli", "time": "t1",
         "findings": [{"where": "a:1", "severity": 2, "what": "first"}], "previous_approval": "approved"},
        {"change_id": "alpha", "commit_id": "c2", "zone": "app", "time": "t2",
         "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
         "previous_approval": None, "extra": [1]},
    ]


@pytest.mark.parametrize("earlier", [None, {}, [None], [{"commit_id": "c", "zone": "app", "findings": ["bad"]}]])
def test_bad_earlier_skips_whole_file_but_keeps_neighbours(team, earlier):
    folder = team.dir / "sent-back"
    folder.mkdir()
    (folder / "a.json").write_text(json.dumps({"change_id": "a", "commit_id": "c", "zone": "app", "findings": []}))
    (folder / "b.json").write_text(json.dumps({"change_id": "bad", "commit_id": "c", "zone": "app", "findings": [], "earlier": earlier}))
    (folder / "c.json").write_text(json.dumps({"change_id": "c", "commit_id": "d", "zone": "cli", "findings": []}))
    assert cl.sent_back_records(team) == [
        {"change_id": "a", "commit_id": "c", "zone": "app", "findings": []},
        {"change_id": "c", "commit_id": "d", "zone": "cli", "findings": []},
    ]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
