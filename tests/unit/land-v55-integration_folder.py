"""Unit contracts for seeding the integration folder."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_integration_folder_unit", str(ROOT / "bin" / "codeteam-land"))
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
    folder = root / "jj-integration"
    team = SimpleNamespace(root=root, repo=FakePath(), integration="integration")
    events = []
    seed = Mock(side_effect=lambda *args, **kwargs: events.append("seed"))
    add = Mock(side_effect=lambda *args, **kwargs: events.append("add"))
    monkeypatch.setattr(cl, "seed_folder", seed)
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(), exclude=Mock()))
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(add_zone_folder=add))
    return SimpleNamespace(team=team, folder=folder, seed=seed, add=add, events=events)


def test_existing_integration_is_seeded_without_adding_folder(setup):
    setup.folder.present = True

    assert cl.integration_folder(setup.team, sentinel.cfg) is setup.folder
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    setup.add.assert_not_called()


def test_missing_integration_is_seeded_after_add(setup):
    assert cl.integration_folder(setup.team, sentinel.cfg) is setup.folder
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    assert setup.events == ["add", "seed"]


def test_integration_ignores_seed_return_value(setup):
    setup.folder.present = True
    setup.seed.side_effect = None
    setup.seed.return_value = sentinel.seed_result

    assert cl.integration_folder(setup.team, sentinel.cfg) is setup.folder
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
