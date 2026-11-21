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


@pytest.mark.parametrize("diff, expected", [
    pytest.param("fix\n", ("re-record-fix", "R"), id="exact"),
    pytest.param("fix\nextra\n", None, id="extra-line"),
])
def test_recorded_fix_matches_interdiff(state, diff, expected):
    team, jj = state
    jj.show.return_value = diff
    result = cl.kept_approval(team, "id", "A", "C", Path("cfg"))
    if expected is None:
        assert result is None
    else:
        assert result == expected
    jj.show.assert_called_once_with(team.repo, "id", config=Path("cfg"), approved="R")


@pytest.mark.parametrize("record", [None, {"reviewed": "R"}, {"reviewed": "R", "fix": ""}, {"fix": "fix\n"}, {"reviewed": 5, "fix": "fix\n"}, {"reviewed": "R", "fix": 5}])
def test_missing_or_invalid_fix_record_cannot_keep(state, record):
    team, jj = state
    cl.approval_record.return_value = record
    assert cl.kept_approval(team, "id", "A", "C", Path("cfg")) is None
    jj.show.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
