"""Unit contracts for seeding the integration folder."""
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock, sentinel

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_v55_integration_folder_unit")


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
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(add_zone_folder=add, history=Mock()))
    return SimpleNamespace(team=team, folder=folder, seed=seed, add=add, events=events)


@pytest.mark.parametrize("history,present,ensure_calls", [
    ("jj", True, 0), ("jj", False, 1),
    ("ccwuji", True, 1), ("ccwuji", False, 1),
], ids=["jj-present", "jj-missing", "ccwuji-present", "ccwuji-missing"])
def test_integration_folder(setup, history, present, ensure_calls):
    cl.codeteam_jj.history.return_value = history
    setup.folder.present = present
    if present:
        setup.seed.side_effect = None
        setup.seed.return_value = sentinel.seed_result

    assert cl.integration_folder(setup.team, sentinel.cfg) is setup.folder
    setup.seed.assert_called_once_with(setup.team, setup.folder, wait=False)
    assert cl.ensure_jj_repo.call_count == ensure_calls
    if present:
        setup.add.assert_not_called()
    else:
        assert setup.events == ["add", "seed"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
