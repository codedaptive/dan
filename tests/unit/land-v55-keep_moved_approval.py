import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_keep_moved_approval", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class JjError(Exception):
    pass


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"), manifest="team.toml", m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    jj = SimpleNamespace(JjError=JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="webold"))
    monkeypatch.setattr(cl, "kept_approval", Mock())
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "save_kept_approval", Mock(), raising=False)
    return team, move, jj


def test_keep_moved_approval_unchanged_rerecords(state, capsys):
    team, move, jj = state
    cl.kept_approval.return_value = ("re-record", "webold")
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_called_once_with(team, "webchange", "webold", "webnew", Path("cfg"))
    cl.save_kept_approval.assert_called_once_with(team, "webchange", "webnew", ("re-record", "webold"), "webold", moved=True)
    cl.save_approval.assert_not_called()
    team.notify.assert_not_called()
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_recorded_fix_rerecords(state, capsys):
    team, move, jj = state
    cl.kept_approval.return_value = ("re-record-fix", "R")
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_called_once_with(team, "webchange", "webold", "webnew", Path("cfg"))
    cl.save_kept_approval.assert_called_once_with(team, "webchange", "webnew", ("re-record-fix", "R"), "webold", moved=True)
    cl.save_approval.assert_not_called()
    team.notify.assert_not_called()
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_not_kept_requests_review(state, capsys):
    team, move, jj = state
    cl.kept_approval.return_value = None
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_called_once_with(team, "webchange", "webold", "webnew", Path("cfg"))
    cl.save_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    team.notify.assert_called_once_with(
        "Kong", "REQUEST",
        "webchange of zone/web changed in the move onto main; review it: codeteam-land team.toml show webchange "
        "--since-approval; your latest verdict and findings on it: codeteam-land team.toml findings webchange --by Kong",
        fresh=True,
    )
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_jj_error_requests_review(state, capsys):
    team, move, jj = state
    cl.kept_approval.side_effect = jj.JjError("interdiff failed")
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_called_once_with(team, "webchange", "webold", "webnew", Path("cfg"))
    cl.save_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    team.notify.assert_called_once_with(
        "Kong", "REQUEST",
        "webchange of zone/web changed in the move onto main; review it: codeteam-land team.toml show webchange "
        "--since-approval; your latest verdict and findings on it: codeteam-land team.toml findings webchange --by Kong",
        fresh=True,
    )
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_no_approval_requests_review(state, capsys):
    team, move, jj = state
    cl.approved_commit.return_value = None
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    team.notify.assert_called_once_with(
        "Kong", "REQUEST",
        "webchange of zone/web changed in the move onto main; review it: codeteam-land team.toml show webchange "
        "--since-approval; your latest verdict and findings on it: codeteam-land team.toml findings webchange --by Kong",
        fresh=True,
    )
    assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
