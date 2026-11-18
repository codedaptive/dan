import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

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
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, jj


def test_recorded_fix_keeps_approval(state, capsys):
    team, jj = state
    try:
        cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    except SystemExit as exc:
        pytest.fail(f"recorded fix should keep approval, got exit {exc.code}")
    cl.save_approval.assert_called_once_with(team, "id", "C", "re-record-fix", "A")
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")
    assert jj.unchanged_since.call_args_list == [call(team.repo, "id", "R", config=Path("cfg")), call(team.repo, "id", "A", config=Path("cfg"))]
    assert capsys.readouterr().out == "re-recorded id C (only the recorded fix since R)\n"


def test_extra_line_voids_approval(state, capsys):
    team, jj = state
    jj.show.return_value = "fix\nextra\n"
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    assert exc.value.code == 3
    assert capsys.readouterr().err == "land-change short: changed since its approval at A; Kong reviews it again\n"
    cl.save_approval.assert_not_called()
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


def test_empty_interdiff_still_rerecords_s3(state, capsys):
    team, jj = state
    jj.unchanged_since.side_effect = lambda repo, change, approved, *, config: approved == "A"
    cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    cl.save_approval.assert_called_once_with(team, "id", "C", "re-record", "A")
    assert capsys.readouterr().out == "re-recorded id C (no change since A)\n"
    jj.show.assert_not_called()


@pytest.mark.parametrize("current", ["A", "C"], ids=["approval-is-current", "approval-moved"])
def test_unfolded_recorded_fix_holds_without_writing(state, capsys, current):
    team, jj = state
    jj.unchanged_since.return_value = True
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", current, Path("cfg"))
    assert exc.value.code == 3
    assert capsys.readouterr().err == "land-change short: held: the fix approved with it at R is not folded in yet; fold it into id, then land it again\n"
    jj.unchanged_since.assert_called_once_with(team.repo, "id", "R", config=Path("cfg"))
    cl.save_approval.assert_not_called()


def test_plain_current_approval_returns_without_jj(state):
    team, jj = state
    cl.approval_record.return_value = {"commit_id": "A"}
    cl.check_landing_approval(team, "short", "id", "A", Path("cfg"))
    jj.unchanged_since.assert_not_called()
    jj.show.assert_not_called()
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
