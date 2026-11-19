"""Command contracts for Kong's fix folder."""
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_fix_folder_unit", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
COMMIT = "a" * 40
NAME = "fix-ytqvnlltkqmx"


@pytest.fixture
def unit(tmp_path, monkeypatch):
    team = SimpleNamespace(root=tmp_path / "team", repo=tmp_path / "repo", m={"guard": "Kong"}, v55=True,
                           c=Mock(return_value="GuardOverride"))
    (team.root / "zwt/app").mkdir(parents=True)
    cfg = tmp_path / "config"
    parent = team.root / "exchange/GuardOverride"
    paths = ["app/src", "Makefile"]
    fix = Mock(return_value=(CHANGE, COMMIT, parent / NAME, NAME))
    resolve = Mock(return_value=(CHANGE, COMMIT))
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl, "guard_ledger", Mock(return_value=None))
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=["missing", "app"]))
    monkeypatch.setattr(cl, "zone_squash", Mock(return_value=CHANGE))
    monkeypatch.setattr(cl, "zone_folder_paths", Mock(return_value=paths))
    monkeypatch.setattr(cl.codeteam_jj, "current_commit", resolve, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "fix_folder", fix)
    return SimpleNamespace(team=team, cfg=cfg, fix=fix, resolve=resolve, parent=parent, paths=paths)


def call(unit, change=CHANGE):
    cl.cmd_fix_folder(unit.team, SimpleNamespace(change=change))


def expected_lines(folder):
    return [f"folder: {folder}", f"workspace: {NAME}", f"commit: {COMMIT}", f"change: {CHANGE}",
            "after the fold, remove the workspace:", f"jj workspace remove {NAME}"]


def test_requires_v55_before_other_work(unit):
    cl.require_v55.side_effect = SystemExit(5)
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 5
    cl.require_v55.assert_called_once_with("fix-folder", unit.team)
    cl.jj_config.assert_not_called()
    unit.resolve.assert_not_called()
    assert not (unit.team.root / "exchange").exists()


def test_guard_ledger_parent_and_zone_paths_are_used(unit, capsys):
    parent = unit.team.root / "design/Reviewer"
    cl.guard_ledger.return_value = parent / "ledger"
    unit.fix.return_value = (CHANGE, COMMIT, parent / NAME, NAME)
    call(unit, "ytqvnllt")
    assert parent.is_dir()
    unit.resolve.assert_called_once_with(unit.team.repo, "ytqvnllt", config=unit.cfg)
    cl.zone_squash.assert_called_once_with(unit.team, "app", unit.cfg)
    cl.zone_folder_paths.assert_called_once_with(unit.team, "app")
    unit.fix.assert_called_once_with(unit.team.repo, parent, CHANGE, unit.paths, config=unit.cfg)
    assert capsys.readouterr().out.splitlines() == expected_lines(parent / NAME)


def test_missing_guard_ledger_uses_kong_override(unit):
    call(unit)
    unit.team.c.assert_called_once_with("kong", "Kong")
    assert unit.parent.is_dir()
    unit.fix.assert_called_once_with(unit.team.repo, unit.parent, CHANGE, unit.paths, config=unit.cfg)


def test_zone_paths_refusal_does_not_create_exchange(unit):
    cl.zone_folder_paths.side_effect = SystemExit(5)
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 5
    assert not (unit.team.root / "exchange").exists()
    unit.fix.assert_not_called()


def test_guard_ledger_expands_home_before_making_parent(unit, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    cl.guard_ledger.return_value = "~/x/Kong/ledger"
    parent = tmp_path / "x/Kong"
    unit.fix.return_value = (CHANGE, COMMIT, parent / NAME, NAME)
    call(unit)
    unit.fix.assert_called_once_with(unit.team.repo, parent, CHANGE, unit.paths, config=unit.cfg)
    assert parent.is_dir()


def test_unowned_change_dies_without_creating_exchange(unit, capsys):
    cl.zone_squash.return_value = "someotherchange"
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 5
    assert f"fix-folder {CHANGE}: no zone's squash record holds {CHANGE}" in capsys.readouterr().err
    assert not (unit.team.root / "exchange").exists()
    unit.fix.assert_not_called()


@pytest.mark.parametrize("error", [ValueError("invalid revision"), cl.codeteam_jj.JjError("no visible commit"),
                                    cl.codeteam_jj.Divergent(CHANGE, ["a", "b"], retry="fix-folder")])
def test_resolution_errors_are_contextual_without_creating_exchange(unit, capsys, error):
    unit.resolve.side_effect = error
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 1
    assert f"fix-folder {CHANGE}: {error}" in capsys.readouterr().err
    assert not (unit.team.root / "exchange").exists()
    unit.fix.assert_not_called()


def test_old_commit_prints_exact_review_warning(unit, capsys):
    call(unit, "bbbbbbbb")
    lines = expected_lines(unit.parent / NAME)
    lines.insert(4, f"bbbbbbbb is not the change's current commit; the folder is on {COMMIT}: review it again before approving")
    assert capsys.readouterr().out.splitlines() == lines


@pytest.mark.parametrize("revision", ["ytqvnllt", "aaaaaaaa"])
def test_current_change_or_commit_prefix_has_no_warning(unit, capsys, revision):
    call(unit, revision)
    assert capsys.readouterr().out.splitlines() == expected_lines(unit.parent / NAME)


def test_parser_dispatches_fix_folder(monkeypatch):
    team = object()
    dispatch = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_fix_folder", dispatch)
    cl.main(["manifest.toml", "fix-folder", CHANGE])
    dispatch.assert_called_once()
    received_team, args = dispatch.call_args.args
    assert received_team is team
    assert args.change == CHANGE


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
