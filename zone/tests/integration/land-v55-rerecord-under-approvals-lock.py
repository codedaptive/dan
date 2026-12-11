"""Approval re-recording and removal hold the same lock."""
import importlib
import json
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_integration_rerecord_under_approvals_lock", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("operation", ["rerecord", "drop", "send-back", "withdraw", "drop-review", "approve-already-moved"])
def test_approval_operations_under_lock(monkeypatch, tmp_path, capsys, operation):
    team = SimpleNamespace(dir=tmp_path, repo=Path("repo"), m={}, c=lambda key, default: default, notify=Mock())
    cl.save_approval(team, "web", "webold", "review", None)
    if operation == "approve-already-moved":
        team.v55, team.zones = True, {"web": []}
        team.m = {"assistants": [{"agent": "integration-builder", "name": "builder"}]}
        monkeypatch.setattr(cl.codeteam_jj, "squash_out", lambda *args: "webchange")
        monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", lambda *args: ("webchange", "webnew"))
        monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda *args: True)
        # team.repo is not a repository: webnew's committer time is given, after webold's approval, so the keep runs
        # forward (made_after_approval).
        monkeypatch.setattr(cl, "commit_times", lambda team, commits: {commit: 4_102_444_800 for commit in commits})
        real_lock = cl.approvals_lock
        moved = []

        @contextmanager
        def move_before_lock(team):
            cl.save_approval(team, "web", "webnew", "re-record", "webold")
            moved.append((team.dir / "approvals" / "webnew.json").read_bytes())
            with real_lock(team):
                yield

        monkeypatch.setattr(cl, "approvals_lock", move_before_lock)
        try:
            result = cl.cmd_approve(team, SimpleNamespace(change="webchange", commit=None))
        except SystemExit as exc:
            result = exc.code
        assert result in (None, 0)
        output = capsys.readouterr()
        assert output.out == "approved webchange webnew (unchanged)\n"
        assert output.err == ""
        assert len(moved) == 1
        assert (team.dir / "approvals" / "webnew.json").read_bytes() == moved[0]
        assert list((team.dir / "approvals").glob("*.json")) == [team.dir / "approvals" / "webnew.json"]
        team.notify.assert_not_called()
        return
    inside = False
    checks, saves, removals = [], [], []
    approved_commit, save_approval, unlink = cl.approved_commit, cl.save_approval, Path.unlink

    @contextmanager
    def recording_lock(_team):
        nonlocal inside
        assert not inside, "approvals lock is not re-entrant"
        inside = True
        try:
            yield
        finally:
            inside = False

    def check(*args, **kwargs):
        checks.append(inside)
        return approved_commit(*args, **kwargs)

    def save(*args, **kwargs):
        saves.append(inside)
        return save_approval(*args, **kwargs)

    def remove(path, *args, **kwargs):
        removals.append(inside)
        return unlink(path, *args, **kwargs)

    monkeypatch.setattr(cl, "approvals_lock", recording_lock)
    if operation == "rerecord":
        monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda *args: True)
        monkeypatch.setattr(cl, "approved_commit", Mock(side_effect=check))
        monkeypatch.setattr(cl, "save_approval", Mock(side_effect=save))
        cl.report_moved_zone(team, "zone/web", SimpleNamespace(status="moved", squash="unchanged", squash_commit="webnew",
                                                                conflicts={}),
                             "main", "webchange", "webold")
        assert checks == [True]
        assert saves == [True]
        assert approved_commit(team, "web", "webnew") == "webnew"
    elif operation == "drop":
        monkeypatch.setattr(Path, "unlink", remove)
        cl.drop_approval(team, "web", "webold")
        assert removals == [True]
        assert approved_commit(team, "web", "webold") is None
    else:
        team.v55, team.root, team.zones = True, tmp_path, {"web": []}
        (tmp_path / "zwt" / "web").mkdir(parents=True)
        sent = tmp_path / "sent-back" / "change.json"
        sent.parent.mkdir()
        sent.write_text(json.dumps({"change_id": "change", "commit_id": "old", "zone": "web", "findings": []}))
        events = []
        read_record, save_record = cl.sent_back_record, cl.save_record
        drop_approval, drop_review, save_withdrawal = cl.drop_approval, cl.drop_squash_review, cl.save_withdrawal

        def observe(name, fn):
            def wrapped(*args, **kwargs):
                events.append((name, inside))
                result = fn(*args, **kwargs)
                if name == "approval":
                    events.append(("approval-return", inside))
                return result
            return wrapped

        monkeypatch.setattr(cl, "sent_back_record", observe("read", read_record))
        monkeypatch.setattr(cl, "save_record", observe("save", save_record))
        monkeypatch.setattr(cl, "drop_approval", observe("approval", drop_approval))
        monkeypatch.setattr(cl, "drop_squash_review", observe("review", drop_review))
        monkeypatch.setattr(cl, "save_withdrawal", observe("withdrawal", save_withdrawal))
        monkeypatch.setattr(Path, "unlink", observe("unlink", unlink))
        monkeypatch.setattr(cl, "git", lambda repo, command, *args, **kwargs: SimpleNamespace(
            returncode=1 if command == "merge-base" else 0, stdout="", stderr=""))
        monkeypatch.setattr(cl.codeteam_jj, "squash_out", lambda *args, **kwargs: "change")
        monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", lambda *args, **kwargs: ("change", "commit"))
        monkeypatch.setattr(cl.codeteam_jj, "zit_lock", lambda *args, **kwargs: nullcontext())

        def withdraw(*args, keep, **kwargs):
            keep("commit")
            return SimpleNamespace(change_id="change", commit_id="commit", conflicted=False)

        monkeypatch.setattr(cl.codeteam_jj, "withdraw", withdraw)
        if operation == "send-back":
            cl.cmd_send_back(team, SimpleNamespace(change="change", commit="commit", finding=[["a:1", "2", "fix"]]))
            assert [event for event in events if event[0] in ("read", "save", "approval")] == [
                ("read", True), ("save", True), ("approval", False)]
        elif operation == "withdraw":
            cl.cmd_squash_withdraw(team, SimpleNamespace(zone="web", reason="fix"))
            assert [event for event in events if event[0] in ("withdrawal", "review")] == [
                ("withdrawal", True), ("review", False)]
        else:
            cl.cmd_squash_withdraw(team, SimpleNamespace(zone="web", reason="fix"))
            assert events[-2:] == [("approval-return", False), ("unlink", True)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
