import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_rerecord_fix", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="A"))
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}))
    monkeypatch.setattr(cl, "kept_approval", Mock())
    monkeypatch.setattr(cl, "save_kept_approval", Mock(), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "die", Mock(side_effect=lambda msg, code=cl.REFUSED: (_ for _ in ()).throw(SystemExit(code))))
    return team, jj


@pytest.mark.parametrize("kept", [("re-record-fix", "R"), ("re-record", "A")], ids=["fix", "s3"])
def test_kept_approval_is_saved_by_helper(state, kept):
    team, jj = state
    cl.kept_approval.return_value = kept
    cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    cl.kept_approval.assert_called_once_with(team, "id", "A", "C", Path("cfg"))
    cl.save_kept_approval.assert_called_once_with(team, "id", "C", kept, "A")
    cl.save_approval.assert_not_called()
    cl.die.assert_not_called()


def test_not_kept_requires_review(state):
    team, jj = state
    cl.kept_approval.return_value = None
    with pytest.raises(SystemExit) as exc:
        cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    assert exc.value.code == 3
    cl.die.assert_called_once_with("approve short: changed since its approval at A; review show --since-approval, then approve short C", cl.GATE)
    cl.save_kept_approval.assert_not_called()


def test_no_previous_approval(state):
    team, jj = state
    with pytest.raises(SystemExit) as exc:
        cl.rerecord_approval(team, "short", "id", "C", None, Path("cfg"))
    assert exc.value.code == cl.REFUSED
    cl.die.assert_called_once_with("approve short: no approval recorded; review it and approve short <commit>")
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()


def test_current_approval_is_unchanged(state, capsys):
    team, jj = state
    cl.rerecord_approval(team, "short", "id", "C", "C", Path("cfg"))
    assert capsys.readouterr().out == "approved id C (unchanged)\n"
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
