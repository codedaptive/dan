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


@pytest.mark.parametrize("broken", [False, True], ids=["symlink", "broken-symlink"])
def test_symlinked_index_selects_folder(land, tmp_path, broken):
    target = tmp_path / ("missing" if broken else "target")
    if not broken:
        target.mkdir()
    (tmp_path / ".codegraph").symlink_to(target, target_is_directory=True)
    team = SimpleNamespace(repo=tmp_path / "repo") if broken else None
    assert land.index_root(team, tmp_path) == tmp_path
