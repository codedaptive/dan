import contextlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_cmd_approve_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"), m={})
    jj = SimpleNamespace(resolve_revision=Mock(side_effect=[("id", "R"), ("parent", "R")]),
                         show=Mock(return_value="fix\n"), fix_diff=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=Path("cfg")))
    monkeypatch.setattr(cl, "jj_failures", lambda label: contextlib.nullcontext())
    team.held, team.saves_under_lock = False, []

    @contextlib.contextmanager
    def recording_lock(_team):
        team.held = True
        try:
            yield
        finally:
            team.held = False

    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    monkeypatch.setattr(cl, "zone_at_commit", Mock(return_value="app"))
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="A"))
    monkeypatch.setattr(cl, "save_approval", Mock(side_effect=lambda *args, **kwargs: team.saves_under_lock.append(team.held)))
    monkeypatch.setattr(cl, "rerecord_approval", Mock())
    return team, jj


@pytest.mark.parametrize("with_fix", [False, True], ids=["plain", "with-fix"])
def test_approve_saves_under_lock(state, capsys, with_fix):
    team, jj = state
    args = SimpleNamespace(change="short", commit="R")
    if with_fix:
        args.with_fix = "F"
    cl.cmd_approve(team, args)
    if with_fix:
        assert jj.resolve_revision.call_args_list == [call(team.repo, "short", config=Path("cfg")), call(team.repo, "F-", config=Path("cfg"))]
        jj.fix_diff.assert_called_once_with(team.repo, "R", "F", config=Path("cfg"))
        cl.save_approval.assert_called_once_with(team, "app", "R", "review-fix", "A", reviewed="R", fix="fix\n")
        assert capsys.readouterr().out == "approved id R with the fix F; land-change holds it until the fix is folded\n"
    else:
        jj.resolve_revision.assert_called_once_with(team.repo, "short", config=Path("cfg"))
        jj.fix_diff.assert_not_called()
        jj.show.assert_not_called()
        cl.save_approval.assert_called_once_with(team, "app", "R", "review", "A")
        assert capsys.readouterr().out == "approved id R\n"
    cl.zone_at_commit.assert_called_once_with(team, "R", Path("cfg"), "approve short")
    cl.approved_commit.assert_called_once_with(team, "app", "R")
    assert team.saves_under_lock == [True]


@pytest.mark.parametrize("commit, error", [
    pytest.param(None, "approve short: --with-fix needs the reviewed COMMIT\n", id="missing"),
    pytest.param("OLD", "approve short: it is at R, not OLD; review it again\n", id="stale"),
])
def test_with_fix_requires_current_reviewed_commit(state, capsys, commit, error):
    team, jj = state
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit=commit, with_fix="F"))
    assert capsys.readouterr().err == error
    jj.resolve_revision.assert_called_once_with(team.repo, "short", config=Path("cfg"))
    jj.fix_diff.assert_not_called()
    cl.save_approval.assert_not_called()


def test_with_fix_rejects_fix_not_on_reviewed_commit(state, capsys):
    team, jj = state
    jj.resolve_revision.side_effect = [("id", "R"), ("parent", "OTHER")]
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit="R", with_fix="F"))
    assert capsys.readouterr().err == "approve short: fix F is not on R; make it a change on top of the squash\n"
    assert jj.resolve_revision.call_args_list == [call(team.repo, "short", config=Path("cfg")), call(team.repo, "F-", config=Path("cfg"))]
    jj.fix_diff.assert_not_called()
    cl.save_approval.assert_not_called()


def test_empty_fix_is_refused(state, capsys):
    team, jj = state
    jj.fix_diff.return_value = " \n"
    jj.show.return_value = " \n"
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit="R", with_fix="F"))
    assert capsys.readouterr().err == "approve short: F changes nothing since R; approve short R\n"
    jj.fix_diff.assert_called_once_with(team.repo, "R", "F", config=Path("cfg"))
    cl.save_approval.assert_not_called()


def test_without_commit_rerecords_under_the_zone(state):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit=None))
    cl.rerecord_approval.assert_called_once_with(team, "short", "id", "app", "R", "A", Path("cfg"))
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
