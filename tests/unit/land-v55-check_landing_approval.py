from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_check_fix", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch):
    team = SimpleNamespace(repo=Path("repo"))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"commit_id": "A", "reviewed": "R", "fix": "fix\n"}))
    monkeypatch.setattr(cl, "kept_approval", Mock())
    monkeypatch.setattr(cl, "save_kept_approval", Mock(), raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())
    monkeypatch.setattr(cl, "die", Mock(side_effect=lambda msg, code=cl.REFUSED: (_ for _ in ()).throw(SystemExit(code))))
    return team, jj


@pytest.mark.parametrize("dropped", [False, True], ids=["kept", "dropped"])
def test_kept_approval_is_rechecked_under_lock(state, monkeypatch, dropped):
    team, _ = state
    held = False
    reads = []
    record = {"commit_id": "A", "reviewed": "R", "fix": "fix\n"}

    @contextmanager
    def approvals_lock(lock_team):
        nonlocal held
        assert lock_team is team
        held = True
        try:
            yield
        finally:
            held = False

    def read_approval(*args):
        assert args == (team, "app", "C")
        reads.append(held)
        return None if dropped and len(reads) > 1 else record

    def save_approval(*args):
        assert held

    monkeypatch.setattr(cl, "approvals_lock", approvals_lock)
    cl.approval_record.side_effect = read_approval
    cl.kept_approval.return_value = ("re-record-fix", "R")
    if not dropped:
        cl.save_kept_approval.side_effect = save_approval

    exit_code = None
    try:
        cl.check_landing_approval(team, "short", "id", "app", "C", Path("cfg"))
    except SystemExit as exc:
        exit_code = exc.code

    if dropped:
        cl.save_kept_approval.assert_not_called()
        assert exit_code == 3
    else:
        assert exit_code is None
        cl.save_kept_approval.assert_called_once_with(team, "app", "id", "C", ("re-record-fix", "R"), "A")
        cl.die.assert_not_called()
    assert reads == [False, True]
    cl.kept_approval.assert_called_once_with(team, "app", "A", "C", Path("cfg"))
    cl.save_approval.assert_not_called()


@pytest.mark.parametrize("current", ["A", "C"], ids=["approval-is-current", "approval-moved"])
def test_unfolded_recorded_fix_holds_without_writing(state, current):
    team, jj = state
    jj.unchanged_since.return_value = True
    with pytest.raises(SystemExit) as exc:
        cl.check_landing_approval(team, "short", "id", "app", current, Path("cfg"))
    assert exc.value.code == 3
    cl.die.assert_called_once_with("land-change short: held: the fix approved with it at R is not folded in yet; fold it into id, then land it again", cl.GATE)
    jj.unchanged_since.assert_called_once_with(team.repo, current, "R", config=Path("cfg"))
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()


def test_plain_current_approval_returns_without_jj(state):
    team, jj = state
    cl.approval_record.return_value = {"commit_id": "A"}
    cl.check_landing_approval(team, "short", "id", "app", "A", Path("cfg"))
    jj.unchanged_since.assert_not_called()
    jj.show.assert_not_called()
    cl.kept_approval.assert_not_called()
    cl.save_kept_approval.assert_not_called()
    cl.save_approval.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
