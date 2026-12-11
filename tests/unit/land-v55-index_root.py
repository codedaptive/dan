"""Index root selection without touching a filesystem."""
from pathlib import Path
from types import SimpleNamespace

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_index_root", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("paths, expected", [
    pytest.param({".codegraph", ".codegraph/codegraph.db"}, "folder", id="codegraph-only"),
    pytest.param({".codegraph", ".codegraph/codegraph.db", ".codegraph/tessera.db"}, "folder", id="both"),
    pytest.param({".codegraph", ".codegraph/tessera.db"}, "repo", id="tessera-only"),
    pytest.param({".codegraph"}, "folder", id="bare-directory"),
    pytest.param(set(), "repo", id="no-directory"),
])
def test_index_root(monkeypatch, paths, expected):
    folder = Path("/virtual/folder")
    repo = Path("/virtual/repo")
    present = {folder / path for path in paths}
    monkeypatch.setattr(cl.os.path, "lexists", lambda path: Path(path) in present)
    monkeypatch.setattr(cl.os.path, "exists", lambda path: Path(path) in present)
    monkeypatch.setattr(cl.os.path, "isfile", lambda path: Path(path) in present)
    assert cl.index_root(SimpleNamespace(repo=repo), folder) == {"folder": folder, "repo": repo}[expected]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
