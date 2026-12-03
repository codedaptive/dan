"""Withdrawals synchronize publication checks and records with G8."""
import importlib
import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_integration_withdraw_published", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("case, expected_code", [
    pytest.param("published-during-wait", 5, id="published-during-wait"),
    pytest.param("jj-fails-after-save", 1, id="jj-fails-after-save"),
    pytest.param("jj-fails-after-retire", 1, id="jj-fails-after-retire"),
    pytest.param("squash-out-unreadable", 1, id="squash-out-unreadable"),
    pytest.param("git-indeterminate", 1, id="git-indeterminate"),
])
def test_squash_withdraw_publication_window(monkeypatch, tmp_path, capsys, case, expected_code):
    team = SimpleNamespace(v55=True, root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", m={"base": "main"},
                           zones={"web": []}, c=lambda key, default: default, notify=Mock())
    (tmp_path / "zwt" / "web").mkdir(parents=True)
    cl.save_approval(team, "web", "commit", "review", None)
    record = tmp_path / "withdrawn" / "change.json"
    sent_back = tmp_path / "sent-back" / "change.json"
    sent_back.parent.mkdir()
    sent_back.write_text("review")
    fixes = team.dir / cl.FIXES_FILE
    fixes.write_text(json.dumps({"change": ["finding-1"]}))
    entered, inside, retired, failed = False, False, [], []
    checks, saves, removals = [], [], []
    save_withdrawal, unlink = cl.save_withdrawal, Path.unlink

    @contextmanager
    def recording_lock(_team):
        nonlocal entered, inside
        assert not inside
        entered = inside = True
        try:
            yield
        finally:
            inside = False

    def git(repo, *command, **kwargs):
        assert repo == team.repo
        if command[0] == "config":
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if command[0] == "merge-base":
            assert command == ("merge-base", "--is-ancestor", "commit", "refs/heads/main")
            checks.append(inside)
            code = 128 if case == "git-indeterminate" else 0 if case == "published-during-wait" and entered else 1
        else:
            assert command == ("update-ref", "refs/archive/squash/change", "commit")
            assert not inside
            code = 0
        return SimpleNamespace(returncode=code, stdout="", stderr="")

    def save(*args, **kwargs):
        saves.append(inside)
        return save_withdrawal(*args, **kwargs)

    def remove(path, *args, **kwargs):
        if path == record:
            removals.append(inside)
        return unlink(path, *args, **kwargs)

    def withdraw(*args, keep, **kwargs):
        keep("commit")
        if case in ("jj-fails-after-save", "squash-out-unreadable"):
            failed.append(True)
            raise cl.codeteam_jj.JjError("write failed")
        retired.append("change")
        if case == "jj-fails-after-retire":
            raise cl.codeteam_jj.JjError("jj new failed")
        return SimpleNamespace(change_id="change", commit_id="commit", conflicted=False)

    def squash_out(*args, **kwargs):
        assert not inside
        if case == "squash-out-unreadable" and failed:
            raise cl.codeteam_jj.JjError("cannot read")
        return None if retired else "change"

    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    monkeypatch.setattr(cl, "git", git)
    monkeypatch.setattr(cl, "save_withdrawal", save)
    monkeypatch.setattr(Path, "unlink", remove)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", squash_out)
    monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(cl.codeteam_jj, "withdraw", withdraw)

    code = 0
    try:
        cl.cmd_squash_withdraw(team, SimpleNamespace(zone="web", reason="fix"))
    except SystemExit as exc:
        code = exc.code
    error = capsys.readouterr().err
    assert code == expected_code
    if case == "git-indeterminate":
        assert "commit" in error and "128" in error
    assert checks == [True]
    if case == "jj-fails-after-retire":
        assert record.exists()
        assert retired == ["change"]
        assert cl.approved_commit(team, "web", "commit") is None
        assert not sent_back.exists()
        assert "jj new failed" in error and "change is withdrawn" in error and "web:" in error
        assert json.loads(fixes.read_text()) == {"zone/web": ["finding-1"]}
        assert any(to == "Kong" and kind == "NOTE" and all(s in text for s in ("change (zone web)", "fix"))
                   for (to, kind, text), _ in team.notify.call_args_list)
        assert any(to == "Nagatha" and kind == "NOTE" and all(s in text for s in ("change", "fix"))
                   for (to, kind, text), _ in team.notify.call_args_list)
    elif case == "squash-out-unreadable":
        assert record.exists()
        assert not retired
        assert cl.approved_commit(team, "web", "commit") == "commit"
        assert sent_back.exists()
        assert json.loads(fixes.read_text()) == {"change": ["finding-1"]}
        assert "squash-withdraw web: change is recorded as withdrawn" in error and "cannot read" in error
        assert "whether its change ID is retired cannot be read" in error
        assert not any(kind == "NOTE" for (_, kind, _), _ in team.notify.call_args_list)
    else:
        assert not record.exists()
        assert not retired
        assert cl.approved_commit(team, "web", "commit") == "commit"
        assert sent_back.exists()
    assert saves == ([True] if case in ("jj-fails-after-save", "jj-fails-after-retire", "squash-out-unreadable") else [])
    assert removals == ([True] if case == "jj-fails-after-save" else [])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
