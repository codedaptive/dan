"""Unit contracts for the folder-widen command."""
import importlib.machinery
import importlib.util
import posixpath
import subprocess
import sys
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from unittest.mock import Mock, patch, sentinel

import pytest


ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_cmd_folder_widen_unit", str(ROOT / "bin" / "codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


VIRTUAL = "/virtual"


class VirtualPath(PurePosixPath):
    """A path whose resolve is lexical, so the command's tree comparison touches no file system."""

    def resolve(self):
        return VirtualPath(posixpath.normpath(self))


@pytest.fixture
def setup(monkeypatch):
    base = PurePosixPath(VIRTUAL)
    rec = {"workspace": "request-w", "tree": str(base / "request"), "paths": ["app"], "zone": "app"}
    file = SimpleNamespace(exists=Mock(return_value=True))
    team = SimpleNamespace(v55=True, wo_file=Mock(return_value=file), wo=Mock(return_value=rec))
    args = SimpleNamespace(wo="w", tree=str(base / "request"))
    widen = Mock(return_value=())
    config = Mock(return_value=sentinel.cfg)
    monkeypatch.setattr(cl, "widen_request_folder", widen, raising=False)
    monkeypatch.setattr(cl, "jj_config", config)
    monkeypatch.setattr(cl, "Path", VirtualPath)
    return SimpleNamespace(team=team, args=args, rec=rec, file=file, widen=widen, config=config, base=base)


def assert_noop(setup, capsys):
    assert cl.cmd_folder_widen(setup.team, setup.args) in (None, 0)
    setup.config.assert_not_called()
    setup.widen.assert_not_called()
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == ""


def test_non_v55_team_is_noop(setup, capsys):
    setup.team.v55 = False
    assert_noop(setup, capsys)
    setup.team.wo_file.assert_not_called()
    setup.team.wo.assert_not_called()


def test_missing_record_is_noop(setup, capsys):
    setup.file.exists.return_value = False
    assert_noop(setup, capsys)
    setup.team.wo.assert_not_called()


def test_git_work_order_is_noop(setup, capsys):
    del setup.rec["workspace"]
    assert_noop(setup, capsys)


def test_different_tree_is_noop(setup, capsys):
    setup.args.tree = str(setup.base / "other")
    assert_noop(setup, capsys)


def test_matching_tree_prints_added_paths(setup, capsys):
    setup.args.tree = str(setup.base / "other" / ".." / "request")
    setup.widen.return_value = ("temperare.toml", "dep")

    assert cl.cmd_folder_widen(setup.team, setup.args) in (None, 0)
    setup.team.wo.assert_called_once_with("w")
    setup.config.assert_called_once_with(setup.team)
    setup.widen.assert_called_once_with(setup.team, setup.rec, sentinel.cfg)
    out = capsys.readouterr()
    assert out.out == "w: folder widened: temperare.toml, dep\n"
    assert out.err == ""


def test_matching_tree_with_no_added_paths_is_silent(setup, capsys):
    assert cl.cmd_folder_widen(setup.team, setup.args) in (None, 0)
    setup.config.assert_called_once_with(setup.team)
    setup.widen.assert_called_once_with(setup.team, setup.rec, sentinel.cfg)
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == ""


def test_widen_error_exits_one_with_command_context(setup, capsys):
    setup.widen.side_effect = cl.codeteam_jj.JjError("set failed")

    with pytest.raises(SystemExit) as exc:
        cl.cmd_folder_widen(setup.team, setup.args)
    assert exc.value.code == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == "folder-widen w: set failed\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
