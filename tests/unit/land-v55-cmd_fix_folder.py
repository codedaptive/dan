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
                           c=Mock(side_effect=lambda key, default: "Guard"))
    cfg = tmp_path / "config"
    parent = team.root / "exchange/Guard"
    fix = Mock(return_value=(CHANGE, COMMIT, parent / NAME, NAME))
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=cfg))
    monkeypatch.setattr(cl.codeteam_jj, "fix_folder", fix, raising=False)
    return SimpleNamespace(team=team, cfg=cfg, fix=fix, parent=parent)


def call(unit, change=CHANGE):
    cl.cmd_fix_folder(unit.team, SimpleNamespace(change=change))


def test_requires_v55_before_other_work(unit):
    cl.require_v55.side_effect = SystemExit(5)
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 5
    cl.require_v55.assert_called_once_with("fix-folder", unit.team)
    cl.jj_config.assert_not_called()
    unit.fix.assert_not_called()
    assert not unit.team.root.exists()


@pytest.mark.parametrize("existing,expected", [
    (("exchange", "design"), "exchange"),
    (("design",), "design"),
    ((), "exchange"),
])
def test_selects_guard_parent_in_ledger_order(unit, existing, expected):
    for directory in existing:
        (unit.team.root / directory / "Guard").mkdir(parents=True)
    call(unit)
    parent = unit.team.root / expected / "Guard"
    assert parent.is_dir()
    unit.team.c.assert_called_once_with("kong", "Kong")
    cl.jj_config.assert_called_once_with(unit.team)
    unit.fix.assert_called_once_with(unit.team.repo, parent, CHANGE, config=unit.cfg)


@pytest.mark.parametrize("error", [ValueError("invalid revision"), cl.codeteam_jj.JjError("no visible commit"),
                                    cl.codeteam_jj.Divergent(CHANGE, ["a", "b"], retry="fix-folder")])
def test_jj_errors_are_contextual_exit_one(unit, capsys, error):
    unit.fix.side_effect = error
    with pytest.raises(SystemExit) as caught:
        call(unit)
    assert caught.value.code == 1
    assert f"fix-folder {CHANGE}: {error}" in capsys.readouterr().err


def test_output_names_folder_workspace_commit_change_and_removal(unit, capsys):
    call(unit)
    output = capsys.readouterr().out
    for value in (str(unit.parent / NAME), NAME, COMMIT, CHANGE):
        assert value in output
    assert output.strip().splitlines()[-1] == f"jj workspace remove {NAME}"


def test_old_commit_warns_that_current_commit_needs_review(unit, capsys):
    call(unit, "bbbbbbbb")
    output = capsys.readouterr().out.lower()
    assert all(value in output for value in ("bbbbbbbb", COMMIT, "current", "review"))
    assert output.strip().splitlines()[-1] == f"jj workspace remove {NAME}"


def test_current_commit_prefix_does_not_warn(unit, capsys):
    call(unit, "aaaaaaaa")
    assert "review" not in capsys.readouterr().out.lower()


def test_parser_dispatches_fix_folder(monkeypatch):
    team = object()
    dispatch = Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_fix_folder", dispatch, raising=False)
    cl.main(["manifest.toml", "fix-folder", CHANGE])
    dispatch.assert_called_once()
    received_team, args = dispatch.call_args.args
    assert received_team is team
    assert args.change == CHANGE


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
