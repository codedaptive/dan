import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_check_fix", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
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
    cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    cl.kept_approval.assert_called_once_with(team, "id", "A", "C", Path("cfg"))
    cl.save_kept_approval.assert_called_once_with(team, "id", "C", kept, "A")
    cl.save_approval.assert_not_called()
    cl.die.assert_not_called()


def test_not_kept_requires_review(state):
    team, jj = state
    cl.kept_approval.return_value = None
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    assert exc.value.code == 3
    cl.die.assert_called_once_with("land-change short: changed since its approval at A; Kong reviews it again", cl.GATE)
    cl.save_kept_approval.assert_not_called()


@pytest.mark.parametrize("current", ["A", "C"], ids=["approval-is-current", "approval-moved"])
def test_unfolded_recorded_fix_holds_without_writing(state, current):
    team, jj = state
    jj.unchanged_since.return_value = True
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", current, Path("cfg"))
    assert exc.value.code == 3
    cl.die.assert_called_once_with("land-change short: held: the fix approved with it at R is not folded in yet; fold it into id, then land it again", cl.GATE)
    jj.unchanged_since.assert_called_once_with(team.repo, "id", "R", config=Path("cfg"))
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()


def test_no_approval_recorded(state):
    team, jj = state
    cl.approved_commit.return_value = None
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    assert exc.value.code == cl.REFUSED
    cl.die.assert_called_once_with("land-change short: no approval recorded")
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()


def test_plain_current_approval_returns_without_jj(state):
    team, jj = state
    cl.approval_record.return_value = {"commit_id": "A"}
    cl.check_landing_approval(team, "short", "id", "A", Path("cfg"))
    jj.unchanged_since.assert_not_called()
    jj.show.assert_not_called()
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
