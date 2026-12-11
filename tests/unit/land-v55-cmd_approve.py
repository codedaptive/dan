import contextlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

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
    monkeypatch.setattr(cl, "crosses_zones", Mock(return_value=False))
    return team, jj


@pytest.mark.parametrize("with_fix", [pytest.param(False, id="review"), pytest.param(True, id="review-fix")])
def test_approve_saves_under_lock(state, monkeypatch, capsys, with_fix):
    team, jj = state
    args = SimpleNamespace(change="short", commit="R", with_fix="F" if with_fix else None)
    git_reads = {
        ("rev-parse", "--verify", "--quiet", "refs/heads/req/app/F^{commit}"): "TIP",
        ("merge-base", "TIP", "refs/heads/zone/app"): "START",
        ("log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly,separator=)", "R"): "SOURCE",
        ("merge-base", "--is-ancestor", "SOURCE", "START"): "",
    }
    monkeypatch.setattr(cl, "git", Mock(side_effect=lambda repo, *args, **kw:
                                      SimpleNamespace(stdout=git_reads[args], returncode=0)))
    monkeypatch.setattr(cl, "ready_to_builder", Mock())
    cl.cmd_approve(team, args)
    jj.resolve_revision.assert_called_once_with(team.repo, "short")
    jj.show.assert_not_called()
    if with_fix:
        jj.fix_diff.assert_called_once_with(team.repo, "START", "TIP")
        cl.save_approval.assert_called_once_with(team, "app", "R", "review-fix", "A",
                                                 fix={"reviewed": "R", "fix": "fix\n", "fix_request": "F", "fix_tip": "TIP"})
    else:
        jj.fix_diff.assert_not_called()
        cl.save_approval.assert_called_once_with(team, "app", "R", "review", "A")
        assert capsys.readouterr().out == "approved id R\n"
    cl.zone_at_commit.assert_called_once_with(team, "R", "approve short")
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
    jj.resolve_revision.assert_called_once_with(team.repo, "short")
    jj.fix_diff.assert_not_called()
    cl.save_approval.assert_not_called()


def test_without_commit_rerecords_under_the_zone(state):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit=None))
    cl.rerecord_approval.assert_called_once_with(team, "short", "id", "app", "R", "A")
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
