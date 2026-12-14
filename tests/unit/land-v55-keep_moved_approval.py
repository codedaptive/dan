from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_keep_moved_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"), m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    jj = SimpleNamespace(JjError=cl.codeteam_jj.JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "kept_approval", Mock())
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "save_kept_approval", Mock(), raising=False)
    return team, move, jj


def test_keep_moved_approval_no_approval_requests_review(state, capsys):
    team, move, jj = state
    cl.keep_moved_approval(team, "zone/web", move, "main", "webchange", None)
    cl.kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    team.notify.assert_called_once_with("Kong", "REQUEST", "webchange of zone/web changed in the move onto main; review it: show webchange --since-approval; the requests joined since the approval are unknown")
    assert capsys.readouterr() == ("", "")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
