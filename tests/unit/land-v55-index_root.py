"""Index root selection without touching a filesystem."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_index_root", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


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
