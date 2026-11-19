"""Exercise approval callers with the real kept-approval decision."""
import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_integration_approval_keep", str(Path(__file__).resolve().parents[3] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def check_state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="A"))
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, jj


@pytest.fixture
def rerecord_state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, jj


def test_check_landing_empty_interdiff_still_rerecords_s3(check_state, capsys):
    team, jj = check_state
    jj.unchanged_since.side_effect = lambda repo, change, approved, *, config: approved == "A"
    cl.check_landing_approval(team, "short", "id", "C", Path("cfg"))
    cl.save_approval.assert_called_once_with(team, "id", "C", "re-record", "A")
    assert capsys.readouterr().out == "re-recorded id C (no change since A)\n"
    jj.show.assert_not_called()


def test_rerecord_recorded_fix_keeps_approval(rerecord_state, capsys):
    team, jj = rerecord_state
    try:
        cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    except SystemExit as exc:
        pytest.fail(f"recorded fix should keep approval, got exit {exc.code}")
    cl.save_approval.assert_called_once_with(team, "id", "C", "re-record-fix", "A")
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")
    assert capsys.readouterr().out == "re-recorded id C (only the recorded fix since R)\n"


def test_rerecord_extra_line_voids_approval(rerecord_state, capsys):
    team, jj = rerecord_state
    jj.show.return_value = "fix\nextra\n"
    with pytest.raises(SystemExit) as exc:
        cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    assert exc.value.code == 3
    assert capsys.readouterr().err == "approve short: changed since its approval at A; review show --since-approval, then approve short C\n"
    cl.save_approval.assert_not_called()
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


def test_rerecord_empty_interdiff_still_rerecords_s3(rerecord_state, capsys):
    team, jj = rerecord_state
    jj.unchanged_since.return_value = True
    cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    cl.save_approval.assert_called_once_with(team, "id", "C", "re-record", "A")
    assert capsys.readouterr().out == "re-recorded id C (no change since A)\n"
    jj.show.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
