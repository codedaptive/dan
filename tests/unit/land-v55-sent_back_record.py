"""Contracts for parsing one sent-back record."""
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
loader = importlib.machinery.SourceFileLoader("cl_record_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def record():
    return {"change_id": "alpha", "commit_id": "c2", "zone": "app",
            "findings": [{"where": "b:2", "severity": 1, "what": "second"}],
            "time": "later", "previous_approval": None}


def test_old_record_is_returned(tmp_path, record):
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record))
    assert cl.sent_back_record(path) == record


def test_multi_round_record_is_returned(tmp_path, record):
    record["earlier"] = [{"commit_id": "c1", "zone": "cli", "findings": [],
                          "time": "earlier", "previous_approval": None}]
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record))
    assert cl.sent_back_record(path) == record


@pytest.mark.parametrize("kind", ["missing", "directory", "non-json"])
def test_unreadable_or_invalid_json_returns_none(tmp_path, kind):
    path = tmp_path / "record.json"
    if kind == "directory":
        path.mkdir()
    elif kind == "non-json":
        path.write_text("not json")
    assert cl.sent_back_record(path) is None


@pytest.mark.parametrize("bad", [
    None, [], 7, {},
    {"change_id": 7, "commit_id": "c", "zone": "z", "findings": []},
    {"change_id": "a", "commit_id": None, "zone": "z", "findings": []},
    {"change_id": "a", "commit_id": "c", "zone": 1, "findings": []},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": {}},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": ["bad"]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": 1, "severity": 2, "what": "x"}]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": "x", "what": "x"}]},
    {"change_id": "a", "commit_id": "c", "zone": "z", "findings": [{"where": "x", "severity": 2, "what": 1}]},
])
def test_bad_top_level_returns_none(tmp_path, bad):
    path = tmp_path / "record.json"
    path.write_text(json.dumps(bad))
    assert cl.sent_back_record(path) is None


@pytest.mark.parametrize("earlier", [
    None, {}, "bad", [None], ["bad"], [{}],
    [{"commit_id": 1, "zone": "app", "findings": []}],
    [{"commit_id": "c", "zone": 1, "findings": []}],
    [{"commit_id": "c", "zone": "app"}],
    [{"commit_id": "c", "zone": "app", "findings": {}}],
    [{"commit_id": "c", "zone": "app", "findings": ["bad"]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": 1, "severity": 2, "what": "x"}]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "what": "x"}]}],
    [{"commit_id": "c", "zone": "app", "findings": [{"where": "x", "severity": 2, "what": 1}]}],
    [{"commit_id": "c", "zone": "app", "findings": []}, None],
])
def test_bad_earlier_returns_none(tmp_path, record, earlier):
    record["earlier"] = earlier
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record))
    assert cl.sent_back_record(path) is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
