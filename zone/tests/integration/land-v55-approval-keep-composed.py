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
    save_approval, whose call the cases assert."""
    team = SimpleNamespace(repo=Path("repo"), dir=tmp_path, m={})
    (tmp_path / "approvals").mkdir()
    (tmp_path / "approvals" / "A.json").write_text(json.dumps({"commit_id": "A", "zone": "app", "reviewed": "R", "fix": "fix\n"}))
    jj = SimpleNamespace(unchanged_since=Mock(return_value=False), show=Mock(return_value="fix\n"))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "save_approval", Mock())
    return team, jj


def test_check_landing_empty_interdiff_still_rerecords_s3(state, capsys):
    team, jj = state
    jj.unchanged_since.side_effect = lambda repo, change, approved, *, config: approved == "A"
    cl.check_landing_approval(team, "short", "id", "app", "C", Path("cfg"))
    cl.save_approval.assert_called_once_with(team, "app", "C", "re-record", "A")
    assert capsys.readouterr().out == "re-recorded id C (no change since A)\n"
    jj.show.assert_not_called()


@pytest.mark.parametrize("mode", ["recorded-fix", "extra-line", "empty-interdiff"],
                         ids=["recorded-fix", "extra-line", "empty-interdiff"])
def test_rerecord_approval(state, capsys, mode):
    team, jj = state
    if mode == "extra-line":
        jj.show.return_value = "fix\nextra\n"
    elif mode == "empty-interdiff":
        jj.unchanged_since.return_value = True
    if mode == "extra-line":
        with pytest.raises(SystemExit) as exc:
            cl.rerecord_approval(team, "short", "id", "app", "C", "A", Path("cfg"))
        assert exc.value.code == 3
        assert capsys.readouterr().err == "approve short: changed since its approval at A; review show --since-approval, then approve short C\n"
        cl.save_approval.assert_not_called()
    else:
        cl.rerecord_approval(team, "short", "id", "app", "C", "A", Path("cfg"))
        how = "re-record-fix" if mode == "recorded-fix" else "re-record"
        cl.save_approval.assert_called_once_with(team, "app", "C", how, "A")
        output = ("re-recorded id C (only the recorded fix since R)\n" if mode == "recorded-fix"
                  else "re-recorded id C (no change since A)\n")
        assert capsys.readouterr().out == output
    if mode == "empty-interdiff":
        jj.show.assert_not_called()
    else:
        jj.show.assert_called_once_with(team.repo, "C", config=Path("cfg"), approved="R")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
