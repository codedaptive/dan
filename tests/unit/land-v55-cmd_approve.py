import contextlib
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_cmd_approve_fix", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(resolve_revision=Mock(return_value=("id", "C")), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=Path("cfg")))
    monkeypatch.setattr(cl, "jj_failures", lambda label: contextlib.nullcontext())
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="A"))
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "rerecord_approval", Mock())
    return team, jj


def test_with_fix_records_current_and_reviewed(state, capsys):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit="R", with_fix=True))
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")
    cl.save_approval.assert_called_once_with(team, "id", "C", "review-fix", "A", reviewed="R", fix="fix\n")
    assert capsys.readouterr().out == "approved id C with its fix since R\n"


def test_empty_fix_is_refused(state, capsys):
    team, jj = state
    jj.show.return_value = " \n"
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit="R", with_fix=True))
    assert capsys.readouterr().err == "approve short: no fix since R; approve short C\n"
    cl.save_approval.assert_not_called()
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


def test_with_fix_requires_reviewed_commit(state, capsys):
    team, jj = state
    with pytest.raises(SystemExit):
        cl.cmd_approve(team, SimpleNamespace(change="short", commit=None, with_fix=True))
    assert capsys.readouterr().err == "approve short: --with-fix needs the reviewed COMMIT\n"
    cl.save_approval.assert_not_called()
    jj.show.assert_not_called()


def test_namespace_without_with_fix_retains_plain_review(state, capsys):
    team, jj = state
    cl.cmd_approve(team, SimpleNamespace(change="short", commit="C"))
    cl.save_approval.assert_called_once_with(team, "id", "C", "review", "A")
    assert capsys.readouterr().out == "approved id C\n"
    jj.show.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
