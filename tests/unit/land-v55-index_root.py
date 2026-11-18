"""Index root selection without touching a filesystem."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_index_root", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_present_index_selects_folder_without_reading_team(monkeypatch):
    folder = Path("/virtual/folder")
    lexists = Mock(return_value=True)
    monkeypatch.setattr(cl.os.path, "lexists", lexists)
    assert cl.index_root(None, folder) == folder
    lexists.assert_called_once_with(folder / ".codegraph")


def test_absent_index_selects_repo(monkeypatch):
    folder = Path("/virtual/folder")
    repo = Path("/virtual/repo")
    lexists = Mock(return_value=False)
    monkeypatch.setattr(cl.os.path, "lexists", lexists)
    assert cl.index_root(SimpleNamespace(repo=repo), folder) == repo
    lexists.assert_called_once_with(folder / ".codegraph")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
