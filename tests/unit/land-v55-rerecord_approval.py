"""rerecord_approval keeping an approval across only its recorded fix. Its other outcomes (unchanged, re-record, no
record, changed since approval) are zone/tests/integration/land-v55-seat.py's test_approve_ tests, through
cmd_approve."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_rerecord_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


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


def test_kept_fix_approval_is_saved_by_helper(state):
    team, jj = state
    kept = ("re-record-fix", "R")
    cl.kept_approval.return_value = kept
    cl.rerecord_approval(team, "short", "id", "C", "A", Path("cfg"))
    cl.kept_approval.assert_called_once_with(team, "id", "A", "C", Path("cfg"))
    cl.save_kept_approval.assert_called_once_with(team, "id", "C", kept, "A")
    cl.save_approval.assert_not_called()
    cl.die.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
