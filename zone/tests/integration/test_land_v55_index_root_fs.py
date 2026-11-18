"""Index root selection against real directories and links."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def land(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader("index_root_codeteam_land", str(ROOT / "bin/codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cl = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, loader.name, cl)
    loader.exec_module(cl)
    return cl


def test_directory_index_selects_folder(land, tmp_path):
    (tmp_path / ".codegraph").mkdir()
    assert land.index_root(None, tmp_path) == tmp_path


def test_symlinked_index_selects_folder(land, tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (tmp_path / ".codegraph").symlink_to(target, target_is_directory=True)
    assert land.index_root(None, tmp_path) == tmp_path


def test_broken_symlinked_index_selects_folder_not_repo(land, tmp_path):
    (tmp_path / ".codegraph").symlink_to(tmp_path / "missing", target_is_directory=True)
    repo = tmp_path / "repo"
    assert land.index_root(SimpleNamespace(repo=repo), tmp_path) == tmp_path


def test_absent_index_selects_repo(land, tmp_path):
    repo = tmp_path / "repo"
    assert land.index_root(SimpleNamespace(repo=repo), tmp_path) == repo
