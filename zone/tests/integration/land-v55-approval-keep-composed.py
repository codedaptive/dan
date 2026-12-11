"""Exercise approval callers with the real kept-approval decision."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_integration_approval_keep", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def state(monkeypatch, tmp_path):
    """The real approval_record reads zone app's record from a temporary approvals folder; jj is faked, and so is
    save_approval, whose call the cases assert. Every commit was made after the approval (commit_times), so G6's keep
    runs forward."""
    team = SimpleNamespace(repo=Path("repo"), dir=tmp_path, m={})
    monkeypatch.setattr(cl, "landing_when", lambda *args: "it crosses no zone: land it now")
    (tmp_path / "approvals").mkdir()
    (tmp_path / "approvals" / "A.json").write_text(json.dumps({"commit_id": "A", "zone": "app", "reviewed": "R", "fix": "fix\n",
                                                               "approved": "2026-11-23T10:00:00+00:00"}))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), fix_diff=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "commit_times", lambda team, commits: {commit: 2_000_000_000 for commit in commits})
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, jj


def test_check_landing_empty_interdiff_still_rerecords_s3(state, capsys):
    team, jj = state
    jj.unchanged_since.side_effect = lambda repo, change, approved: approved == "A"
    cl.check_landing_approval(team, "short", "id", "app", "C")
    cl.save_approval.assert_called_once_with(team, "app", "C", "re-record", "A")
    assert capsys.readouterr().out == "re-recorded id C (no change since A)\n"
    jj.fix_diff.assert_not_called()


@pytest.mark.parametrize("mode", ["recorded-fix", "extra-line", "empty-interdiff"],
                         ids=["recorded-fix", "extra-line", "empty-interdiff"])
def test_rerecord_approval(state, capsys, mode):
    team, jj = state
    if mode == "extra-line":
        jj.fix_diff.return_value = "fix\nextra\n"
    elif mode == "empty-interdiff":
        jj.unchanged_since.return_value = True
    exit_code = None
    try:
        cl.rerecord_approval(team, "short", "id", "app", "C", "A")
    except SystemExit as exc:
        exit_code = exc.code
    if mode == "extra-line":
        assert exit_code == 3
        assert capsys.readouterr().err == "approve short: changed since its approval at A; review show --since-approval, then approve short C\n"
        cl.save_approval.assert_not_called()
    else:
        assert exit_code is None
        how = "re-record-fix" if mode == "recorded-fix" else "re-record"
        cl.save_approval.assert_called_once_with(team, "app", "C", how, "A")
        output = ("re-recorded id C (only the recorded fix since A)\n" if mode == "recorded-fix"
                  else "re-recorded id C (no change since A)\n")
        assert capsys.readouterr().out == output
    if mode == "empty-interdiff":
        jj.fix_diff.assert_not_called()
    else:
        jj.fix_diff.assert_called_once_with(team.repo, "A", "C")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
