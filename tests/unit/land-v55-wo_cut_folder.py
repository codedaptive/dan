"""Request folder preparation happens only after its add succeeds."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_wo_cut_prepare_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class FakePath:
    def __init__(self, name="root", parent=None):
        self.name = name
        self.parent = parent
        self.children = {}
        self.mkdir = Mock()
        self.present = False

    def __truediv__(self, name):
        return self.children.setdefault(name, FakePath(name, self))

    def __str__(self):
        return f"{self.parent}/{self.name}" if self.parent else self.name

    def exists(self):
        return self.present


@pytest.fixture
def setup(monkeypatch):
    events = []
    records = {}
    record = SimpleNamespace(exists=lambda: "w" in records,
                             unlink=Mock(side_effect=lambda: records.pop("w")))
    root = FakePath()
    team = SimpleNamespace(root=root, repo=root / "repo", wo_file=Mock(return_value=record),
                           save_wo=lambda rec: records.update({rec["wo"]: rec}))
    path = root / "wo" / "app" / "w"
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(root / "zone", "zone/app")))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "now", Mock(return_value="now"))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    add = Mock(side_effect=lambda *args, **kw: events.append("add"))
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    prepare = Mock(side_effect=lambda *args: events.append("prepare"))
    monkeypatch.setattr(cl, "prepare", prepare)
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]),
                        exclude=Mock(side_effect=lambda *args: events.append("exclude"))))
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    return SimpleNamespace(team=team, path=path, record=record, records=records,
                           add=add, prepare=prepare, events=events)


def test_prepare_once_after_add_before_exclude(setup):
    assert cl.wo_cut_folder(setup.team, "app", "w", None) == setup.path
    setup.prepare.assert_called_once_with(setup.team, setup.path)
    assert setup.events == ["add", "prepare", "exclude"]


def test_add_failure_does_not_prepare(setup):
    setup.add.side_effect = cl.codeteam_jj.JjError("add failed")
    with pytest.raises(cl.codeteam_jj.JjError):
        cl.wo_cut_folder(setup.team, "app", "w", None)
    setup.prepare.assert_not_called()


def test_prepare_failure_propagates_and_keeps_record(setup):
    setup.prepare.side_effect = SystemExit(1)
    with pytest.raises(SystemExit) as exc:
        cl.wo_cut_folder(setup.team, "app", "w", None)
    assert exc.value.code == 1
    assert setup.record.exists()
    assert setup.records["w"]["tree"] == "root/wo/app/w"
    setup.record.unlink.assert_not_called()
    assert "exclude" not in setup.events


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
