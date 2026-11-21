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


@pytest.mark.parametrize("present, team, expected", [
    pytest.param(True, None, Path("/virtual/folder"), id="folder"),
    pytest.param(False, SimpleNamespace(repo=Path("/virtual/repo")), Path("/virtual/repo"), id="repo"),
])
def test_index_root(monkeypatch, present, team, expected):
    folder = Path("/virtual/folder")
    lexists = Mock(return_value=present)
    monkeypatch.setattr(cl.os.path, "lexists", lexists)
    assert cl.index_root(team, folder) == expected
    lexists.assert_called_once_with(folder / ".codegraph")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
