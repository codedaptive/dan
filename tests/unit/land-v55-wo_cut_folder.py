"""Request folder preparation happens only after its add succeeds."""
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_wo_cut_prepare_unit")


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
                           save_wo=lambda rec: records.update({rec["wo"]: rec}), c=lambda key, default: default)
    path = root / "wo" / "app" / "w"
    monkeypatch.setattr(cl, "jj_config", Mock(return_value="cfg"))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "zone_set", Mock(return_value=None))  # the request is in no landing set
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(return_value=(root / "zone", "zone/app")))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "covered_check_files", Mock(return_value=[]))
    widen = Mock(side_effect=lambda *args, **kw: events.append("widen"))
    monkeypatch.setattr(cl.codeteam_jj, "widen_folder", widen)
    monkeypatch.setattr(cl, "now", Mock(return_value="now"))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    add = Mock(side_effect=lambda *args, **kw: events.append("add"))
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    clone_build_output = Mock(side_effect=lambda *args: events.append("clone_build_output"))
    monkeypatch.setattr(cl, "clone_build_output", clone_build_output)
    prepare = Mock(side_effect=lambda *args: events.append("prepare"))
    monkeypatch.setattr(cl, "prepare", prepare)
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]),
                        exclude=Mock(side_effect=lambda *args: events.append("exclude"))))
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    return SimpleNamespace(team=team, path=path, record=record, records=records,
                           add=add, widen=widen, clone_build_output=clone_build_output, prepare=prepare, events=events)


def test_prepare_once_after_add_before_exclude(setup):
    assert cl.wo_cut_folder(setup.team, "app", "w", None) == setup.path
    setup.prepare.assert_called_once_with(setup.team, setup.path)
    assert setup.events == ["add", "clone_build_output", "prepare", "exclude"]
    setup.clone_build_output.assert_called_once_with(setup.team.root / "zone", setup.path)
    setup.widen.assert_not_called()


@pytest.mark.parametrize("covers", [["lib/x.py"]], ids=["nested-covered-file"])
def test_cut_widens_covered_files_after_add(setup, covers):
    cl.covered_check_files.return_value = covers
    assert cl.wo_cut_folder(setup.team, "app", "w", ["app"]) == setup.path
    assert setup.records["w"]["paths"] == ["app", "lib/x.py"]
    setup.add.assert_called_once_with(setup.team.repo, setup.team.root / "zone", setup.path,
                                      "rwt-w", "zone/app", ["app"], config="cfg")
    setup.widen.assert_called_once_with(setup.path, ["lib/x.py"], config="cfg")
    assert setup.events == ["add", "widen", "clone_build_output", "prepare", "exclude"]


def test_add_failure_does_not_prepare(setup):
    setup.add.side_effect = cl.codeteam_jj.JjError("add failed")
    with pytest.raises(cl.codeteam_jj.JjError):
        cl.wo_cut_folder(setup.team, "app", "w", None)
    setup.prepare.assert_not_called()
    setup.clone_build_output.assert_not_called()


def test_prepare_failure_propagates_and_keeps_record(setup):
    setup.prepare.side_effect = SystemExit(1)
    with pytest.raises(SystemExit) as exc:
        cl.wo_cut_folder(setup.team, "app", "w", None)
    assert exc.value.code == 1
    assert setup.record.exists()
    assert setup.records["w"]["tree"] == "root/wo/app/w"
    setup.record.unlink.assert_not_called()
    assert "exclude" not in setup.events


@pytest.mark.parametrize("operation", ["add", "widen"])
def test_cut_waits_for_busy_folder(setup, monkeypatch, capsys, operation):
    error = cl.codeteam_jj.JjError("ccwuji folder busy")
    error.answer = {"verb": "folder", "ok": False, "outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    sleep = Mock()
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=sleep))
    cl.covered_check_files.return_value = ["lib/x.py"]
    failing = getattr(setup, operation)
    failing.side_effect = [error, None]
    try:
        result = cl.wo_cut_folder(setup.team, "app", "w", None)
    except cl.codeteam_jj.JjError as exc:
        result = exc
    assert result == setup.path
    assert failing.call_count == 2 and sleep.call_count == 1
    assert setup.record.exists()
    setup.record.unlink.assert_not_called()
    cl.ensure_zone_folder.assert_called_once_with(setup.team, "app", "cfg", wait=True)
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and "pid 4242" in lines[0]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
