# codechi:test zut
"""Index root selection without touching a filesystem."""

from pathlib import Path
from types import SimpleNamespace

import dan.landing.folders.index as subject
import pytest
from dan.testing.landing_review import review_ports  # noqa: F401


@pytest.mark.parametrize(
    "paths, expected",
    [
        pytest.param({".codegraph", ".codegraph/codegraph.db"}, "folder", id="codegraph-only"),
        pytest.param({".codegraph", ".codegraph/codegraph.db", ".codegraph/tessera.db"}, "folder", id="both"),
        pytest.param({".codegraph", ".codegraph/tessera.db"}, "repo", id="tessera-only"),
        pytest.param({".codegraph"}, "folder", id="bare-directory"),
        pytest.param(set(), "repo", id="no-directory"),
    ],
)
def test_index_root(ports, monkeypatch, paths, expected):
    folder = Path("/virtual/folder")
    repo = Path("/virtual/repo")
    for path in sorted(paths):
        if path == ".codegraph":
            ports.files.ensure_folder(folder / path)
        else:
            ports.files.write_text(folder / path, "")
    assert subject.index_root(ports, SimpleNamespace(repo=repo), folder) == {"folder": folder, "repo": repo}[expected]
