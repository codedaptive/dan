import contextlib
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_cmd_approve_fix", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(resolve_revision=Mock(side_effect=[("id", "R"), ("parent", "R")]),
                         show=Mock(return_value="fix\n"), fix_diff=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=Path("cfg")))
    monkeypatch.setattr(cl, "jj_failures", lambda label: contextlib.nullcontext())
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="A"))
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "rerecord_approval", Mock())
    return team, jj


def test_with_fix_records_reviewed_before_fold(state, capsys):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit="R", with_fix="F"))
    assert jj.resolve_revision.call_args_list == [call(team.repo, "short", config=Path("cfg")), call(team.repo, "F-", config=Path("cfg"))]
    jj.fix_diff.assert_called_once_with(team.repo, "R", "F", config=Path("cfg"))
    cl.save_approval.assert_called_once_with(team, "id", "R", "review-fix", "A", reviewed="R", fix="fix\n")
    assert capsys.readouterr().out == "approved id R with the fix F; land-change holds it until the fix is folded\n"


def test_with_fix_requires_reviewed_commit(state, capsys):
    team, jj = state
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit=None, with_fix="F"))
    assert capsys.readouterr().err == "approve short: --with-fix needs the reviewed COMMIT\n"
    jj.resolve_revision.assert_called_once_with(team.repo, "short", config=Path("cfg"))
    jj.fix_diff.assert_not_called()
    cl.save_approval.assert_not_called()


def test_with_fix_rejects_reviewed_commit_that_is_not_current(state, capsys):
    team, jj = state
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit="OLD", with_fix="F"))
    assert capsys.readouterr().err == "approve short: it is at R, not OLD; review it again\n"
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


def test_namespace_without_with_fix_retains_plain_review(state, capsys):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit="R"))
    cl.save_approval.assert_called_once_with(team, "id", "R", "review", "A")
    assert capsys.readouterr().out == "approved id R\n"
    jj.resolve_revision.assert_called_once_with(team.repo, "short", config=Path("cfg"))
    jj.fix_diff.assert_not_called()
    jj.show.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
