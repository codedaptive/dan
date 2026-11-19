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
    team = SimpleNamespace(repo=Path("repo"), m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    jj = SimpleNamespace(JjError=JjError, unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="webold"))
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}))
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, move, jj


def test_keep_moved_approval_recorded_fix_keeps_approval(state, capsys):
    team, move, jj = state
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    cl.approval_record.assert_called_once_with(team, "webchange")
    jj.show.assert_called_once_with(team.repo, "webchange", config=Path("cfg"), approved="R")
    cl.save_approval.assert_called_once_with(team, "webchange", "webnew", "re-record-fix", "webold")
    team.notify.assert_not_called()
    assert capsys.readouterr() == ("re-recorded webchange webnew (moved, only the recorded fix since R)\n", "")


def test_keep_moved_approval_changed_interdiff_requests_review(state, capsys):
    team, move, jj = state
    jj.show.return_value = "fix\nextra\n"
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    cl.approval_record.assert_called_once_with(team, "webchange")
    jj.show.assert_called_once_with(team.repo, "webchange", config=Path("cfg"), approved="R")
    cl.save_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_no_recorded_fix_requests_review(state, capsys):
    team, move, jj = state
    cl.approval_record.return_value = {}
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    cl.approval_record.assert_called_once_with(team, "webchange")
    jj.show.assert_not_called()
    cl.save_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_no_approval_requests_review(state, capsys):
    team, move, jj = state
    cl.approved_commit.return_value = None
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_not_called()
    cl.approval_record.assert_not_called()
    jj.show.assert_not_called()
    cl.save_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    assert capsys.readouterr() == ("", "")


def test_keep_moved_approval_empty_interdiff_keeps_approval(state, capsys):
    team, move, jj = state
    jj.unchanged_since.return_value = True
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    cl.approval_record.assert_not_called()
    jj.show.assert_not_called()
    cl.save_approval.assert_called_once_with(team, "webchange", "webnew", "re-record", "webold")
    team.notify.assert_not_called()
    assert capsys.readouterr() == ("re-recorded webchange webnew (moved, no change since webold)\n", "")


def test_keep_moved_approval_jj_error_requests_review(state, capsys):
    team, move, jj = state
    jj.unchanged_since.side_effect = jj.JjError("interdiff failed")
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    jj.unchanged_since.assert_called_once_with(team.repo, "webchange", "webold", config=Path("cfg"))
    cl.approval_record.assert_not_called()
    jj.show.assert_not_called()
    cl.save_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
