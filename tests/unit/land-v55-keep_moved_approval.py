from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_keep_moved_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


class JjError(Exception):
    pass


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"), m={}, c=lambda key, default: default, notify=Mock())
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


def test_keep_moved_approval_no_approval_requests_review(state, capsys):
    team, move, jj = state
    cl.approved_commit.return_value = None
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", Path("cfg"))
    cl.approved_commit.assert_called_once_with(team, "webchange")
    cl.kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval")
    assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
