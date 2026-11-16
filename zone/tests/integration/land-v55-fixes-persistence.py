"""record_fixes and close_fixes on the real fix-list file.

These run the real FindingsLock and save_record on a temp folder, so they are zone integration tests (rule 11);
tests/unit/land-v55-record_fixes.py and tests/unit/land-v55-close_fixes.py hold the same cases with those faked.
"""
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

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="zone integration test",
)

ROOT = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_fixes_persistence", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_missing_file_is_created(tmp_path):
    cl.record_fixes(SimpleNamespace(dir=tmp_path), "change", ["f#1"])
    assert json.loads((tmp_path / "v55-fixes.json").read_text()) == {"change": ["f#1"]}


def test_append_preserves_order_and_deduplicates(tmp_path):
    path = tmp_path / "v55-fixes.json"
    path.write_text(json.dumps({"change": ["f#1", "f#2"], "other": ["g#1"]}))
    cl.record_fixes(SimpleNamespace(dir=tmp_path), "change", ["f#2", "f#3", "f#1", "f#3"])
    assert json.loads(path.read_text()) == {"change": ["f#1", "f#2", "f#3"], "other": ["g#1"]}


def test_close_open_findings_and_remove_only_change(tmp_path, monkeypatch):
    path = tmp_path / "v55-fixes.json"
    path.write_text(json.dumps({"change": ["f#1", "f#2", "f#3"], "other": ["f#4"]}))
    team = SimpleNamespace(dir=tmp_path)
    monkeypatch.setattr(cl, "find_finding", lambda team, fid: {"f#1": {"state": "open"}, "f#2": {"state": "closed"}}.get(fid))
    update = Mock()
    monkeypatch.setattr(cl, "update_finding", update)
    monkeypatch.setattr(cl, "now", lambda: "now")
    assert cl.close_fixes(team, "change") == ["f#1"]
    update.assert_called_once_with(team, "f#1", state="closed", fixed_by="change", closed="now")
    assert json.loads(path.read_text()) == {"other": ["f#4"]}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
