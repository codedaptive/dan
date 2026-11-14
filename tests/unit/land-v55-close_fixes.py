"""Close only the open findings named by the published change."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_close_fixes", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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


def test_absent_entry_does_not_write(tmp_path, monkeypatch):
    save = Mock()
    monkeypatch.setattr(cl, "save_record", save)
    assert cl.close_fixes(SimpleNamespace(dir=tmp_path), "missing") == []
    save.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
