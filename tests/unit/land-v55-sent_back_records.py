"""Contracts for reading all sent-back records."""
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
loader = importlib.machinery.SourceFileLoader("cl_records_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


# Unit tests fake sent_back_record in another file; tests needing a record install their own fake.
@pytest.fixture(autouse=True)
def fake_sent_back_record(monkeypatch):
    monkeypatch.setattr(cl, "sent_back_record", Mock(side_effect=AssertionError("real sent_back_record reached")))


@pytest.fixture
def team(tmp_path):
    return SimpleNamespace(v55=True, dir=tmp_path)


def test_missing_directory_returns_empty(team):
    assert cl.sent_back_records(team) == []
    assert not (team.dir / "sent-back").exists()


def test_records_in_filename_order_include_approved_and_preserve_fields(team, monkeypatch):
    records = {
        "a.json": {"change_id": "z", "commit_id": "one", "zone": "app", "findings": [], "extra": [1]},
        "z.json": {"change_id": "a", "commit_id": "two", "zone": "cli", "time": "2026-11-16T09:00:00-06:00", "findings": [{"where": "a:1", "severity": None, "what": "x"}]},
    }
    monkeypatch.setattr(cl, "sent_back_record", lambda path: records[path.name])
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
