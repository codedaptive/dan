"""rerecord_approval keeping an approval across only its recorded fix. Its other outcomes (unchanged, re-record, no
record, changed since approval) are zone/tests/integration/land-v55-seat.py's test_approve_ tests, through
cmd_approve."""
import contextlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_rerecord_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"), m={})
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"commit_id": "A", "reviewed": "R", "fix": "fix\n"}))
    monkeypatch.setattr(cl, "kept_approval", Mock())
    team.held, team.saves_under_lock = False, []

    @contextlib.contextmanager
    def recording_lock(_team):
        team.held = True
        try:
            yield
        finally:
            team.held = False

    monkeypatch.setattr(cl, "save_kept_approval", Mock(side_effect=lambda *args, **kwargs: team.saves_under_lock.append(team.held)), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    monkeypatch.setattr(cl, "die", Mock(side_effect=lambda msg, code=cl.REFUSED: (_ for _ in ()).throw(SystemExit(code))))
    return team, jj


@pytest.mark.parametrize("recorded_commit", ["A", "B"], ids=["kept", "dropped"])
def test_kept_fix_approval_is_saved_by_helper(state, recorded_commit):
    team, jj = state
    kept = ("re-record-fix", "R")
    cl.kept_approval.return_value = kept
    cl.approval_record.return_value = {"commit_id": recorded_commit, "reviewed": "R", "fix": "fix\n"}
    if recorded_commit == "B":
        with pytest.raises(SystemExit) as exc:
            cl.rerecord_approval(team, "short", "id", "app", "C", "A", Path("cfg"))
        assert exc.value.code == 3
        cl.save_kept_approval.assert_not_called()
        assert team.saves_under_lock == []
    else:
        cl.rerecord_approval(team, "short", "id", "app", "C", "A", Path("cfg"))
        cl.save_kept_approval.assert_called_once_with(team, "app", "id", "C", kept, "A")
        assert team.saves_under_lock == [True]
        cl.die.assert_not_called()
    cl.kept_approval.assert_called_once_with(team, "app", "A", "C", Path("cfg"))
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
