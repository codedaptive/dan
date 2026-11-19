import importlib.machinery
import importlib.util
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_kept_approval", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    return team, jj


def test_empty_interdiff_keeps_s3_without_show(state):
    team, jj = state
    jj.unchanged_since.return_value = True
    assert cl.kept_approval(team, "id", "A", "C", Path("cfg")) == ("re-record", "A")
    jj.unchanged_since.assert_called_once_with(team.repo, "id", "A", config=Path("cfg"))
    jj.show.assert_not_called()


def test_exact_recorded_fix_keeps_reviewed_commit(state):
    team, jj = state
    assert cl.kept_approval(team, "id", "A", "C", Path("cfg")) == ("re-record-fix", "R")
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


def test_extra_line_voids_approval(state):
    team, jj = state
    jj.show.return_value = "fix\nextra\n"
    assert cl.kept_approval(team, "id", "A", "C", Path("cfg")) is None
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


@pytest.mark.parametrize("record", [None, {"reviewed": "R"}, {"reviewed": "R", "fix": ""}, {"fix": "fix\n"}, {"reviewed": 5, "fix": "fix\n"}, {"reviewed": "R", "fix": 5}])
def test_missing_or_invalid_fix_record_cannot_keep(state, record):
    team, jj = state
    cl.approval_record.return_value = record
    assert cl.kept_approval(team, "id", "A", "C", Path("cfg")) is None
    jj.show.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
