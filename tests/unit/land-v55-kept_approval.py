from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_kept_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), fix_diff=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"reviewed": "R", "fix": "fix\n"}), raising=False)
    return team, jj


@pytest.mark.parametrize("diff, expected", [
    pytest.param("fix\n", ("re-record-fix", "R"), id="fix-match"),
    pytest.param("fix\nextra\n", None, id="fix-differs"),
])
def test_kept_approval_fix(state, diff, expected):
    team, jj = state
    jj.fix_diff.return_value = diff
    assert cl.kept_approval(team, "app", "A", "C") == expected
    jj.fix_diff.assert_called_once_with(team.repo, "R", "C")


@pytest.mark.parametrize("record", [None, {"reviewed": "R"}, {"reviewed": "R", "fix": ""}, {"fix": "fix\n"}, {"reviewed": 5, "fix": "fix\n"}, {"reviewed": "R", "fix": 5}])
def test_missing_or_invalid_fix_record_cannot_keep(state, record):
    team, jj = state
    cl.approval_record.return_value = record
    assert cl.kept_approval(team, "app", "A", "C") is None
    jj.unchanged_since.assert_called_once_with(team.repo, "C", "A")
    cl.approval_record.assert_called_once_with(team, "app", "A")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
