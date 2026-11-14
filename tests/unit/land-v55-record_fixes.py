"""Fix-list record contracts."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_record_fixes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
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


def test_empty_fixes_do_not_write(tmp_path, monkeypatch):
    save = Mock()
    monkeypatch.setattr(cl, "save_record", save)
    cl.record_fixes(SimpleNamespace(dir=tmp_path), "change", [])
    save.assert_not_called()
    assert not (tmp_path / "v55-fixes.json").exists()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
