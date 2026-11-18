"""Unit contracts for seeding zone folders outside their lock."""
import fcntl
import importlib.machinery
import importlib.util
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_ensure_zone_folder_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakePath:
    def __init__(self, exists=False, parent=None):
        self.present = exists
        self.parent = parent
        self.children = {}
        self.mkdir = Mock()

    def __truediv__(self, name):
        return self.children.setdefault(name, FakePath(parent=self))

    def exists(self):
        return self.present


@pytest.fixture
def setup(monkeypatch):
    root = FakePath()
    folder = root / "zwt" / "app"
    team = SimpleNamespace(root=root, repo=FakePath(), m={"base": "main"})
    events = []

    class Lock:
        def __enter__(self):
            return self

        def fileno(self):
            return 42

        def __exit__(self, *args):
            events.append("exit")

    seed = Mock(side_effect=lambda *args, **kwargs: events.append("seed"))
    add = Mock(side_effect=lambda *args, **kwargs: events.append("add"))
    flock = Mock(side_effect=lambda *args: events.append("flock"))
    monkeypatch.setitem(cl.ensure_zone_folder.__globals__, "open", Mock(return_value=Lock()))
    monkeypatch.setattr(cl, "seed_folder", seed)
    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(LOCK_NAME="folder.lock", add_zone_folder=add))
    monkeypatch.setattr(cl, "fcntl", SimpleNamespace(flock=flock, LOCK_EX=fcntl.LOCK_EX))
    monkeypatch.setattr(cl, "nullcontext", nullcontext)
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(), exclude=Mock()))
    return SimpleNamespace(team=team, folder=folder, seed=seed, add=add, events=events)


def test_existing_zone_is_seeded_and_returns_folder_and_bookmark(setup):
    setup.folder.present = True

    folder, bookmark = cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)

    assert folder is setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    setup.add.assert_not_called()


def test_missing_zone_is_seeded_after_lock_exit(setup):
    folder, bookmark = cl.ensure_zone_folder(setup.team, "app", sentinel.cfg)

    assert folder is setup.folder
    assert bookmark == "zone/app"
    setup.seed.assert_called_once_with(setup.team, setup.folder)
    assert setup.events == ["flock", "add", "exit", "seed"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
