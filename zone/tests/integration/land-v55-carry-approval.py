"""Squash approval carry, docs-seat approval and landing readiness."""
import importlib
import json
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry(
    "cl_carry_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def setup(tmp_path, monkeypatch):
    (tmp_path / "zwt/app").mkdir(parents=True)
    team = SimpleNamespace(
        dir=tmp_path, root=tmp_path, repo=tmp_path, integration="integration", v55=True,
        zones={"app": ["app"], "other": ["other"]},
        m={"base": "main", "assistants": [{"agent": "integration-builder", "name": "builder"}]},
        c=lambda key, default: default, notify=Mock())
    made = SimpleNamespace(change_id="change", commit_id="new", conflicted=False)
    jj = cl.codeteam_jj
    monkeypatch.setattr(jj, "zit_lock", lambda *args, **kwargs: nullcontext())
    monkeypatch.setattr(jj, "squash_out", lambda *args: "change")
    monkeypatch.setattr(jj, "squash", lambda *args, **kwargs: made)
    monkeypatch.setattr(jj, "rework", lambda *args, **kwargs: made)
    monkeypatch.setattr(jj, "resolve_revision", lambda *args: ("change", "new"))
    monkeypatch.setattr(jj, "unchanged_since", lambda *args, **kwargs: True)
    monkeypatch.setattr(jj, "would_merge", lambda *args, **kwargs: SimpleNamespace(clean=True, paths=[]))
    monkeypatch.setattr(jj, "file_list", lambda *args, **kwargs: ["app/file.py"])
    monkeypatch.setattr(jj, "widen_folder", lambda *args, **kwargs: ())
    monkeypatch.setattr(jj, "_git", lambda *args, **kwargs: SimpleNamespace(stdout="ordinary work\n"))
    monkeypatch.setattr(cl, "git", lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="tip\n", stderr=""))
    monkeypatch.setattr(cl, "commit_times", lambda team, commits: {commit: 4_102_444_800 for commit in commits})
    monkeypatch.setattr(cl, "comment_only_squash", lambda *args, **kwargs: False)
    monkeypatch.setattr(cl, "changed_files", lambda *args, **kwargs: ["app/file.py"])
    monkeypatch.setattr(cl, "reach", lambda *args, **kwargs: ["app"])
    return team


@pytest.mark.parametrize("held,unchanged,expected,line", [
    pytest.param(True, True, True, "approval carried", id="unchanged"),
    pytest.param(True, False, False, "approval not carried", id="changed"),
    pytest.param(False, True, False, None, id="no-approval"),
])
def test_squash_carries_approval(setup, monkeypatch, capsys, held, unchanged, expected, line):
    team = setup
    if held:
        cl.save_approval(team, "app", "old", "review", None)
    monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda *args, **kwargs: unchanged)
    cl.cmd_squash(team, SimpleNamespace(zone="app", message=None, fixes=[]))
    output = capsys.readouterr().out
    path = team.dir / "approvals/new.json"
    assert path.exists() is expected
    if expected:
        record = json.loads(path.read_text())
        assert record["how"] == "re-record"
        assert record["previous"] == "old"
        assert any(call.args[:2] == ("builder", "READY") for call in team.notify.call_args_list)
    else:
        assert not any(call.args[:2] == ("builder", "READY") for call in team.notify.call_args_list)
    assert all(call.args[:2] == ("builder", "READY") for call in team.notify.call_args_list)
    assert (line in output) if line else ("approval carried" not in output and "approval not carried" not in output)


@pytest.mark.parametrize("rework,subjects,comment_only,clean,approved", [
    pytest.param(False, ["docs: follow squash app"], True, True, True, id="first"),
    pytest.param(True, ["docs: follow squash app", "docs: follow squash other"], True, True, True, id="rework"),
    pytest.param(False, ["docs: follow squash app", "feature: code"], True, True, False, id="other-subject"),
    pytest.param(False, ["docs: follow squash app"], False, True, False, id="code-diff"),
    pytest.param(False, ["docs: follow squash app"], True, False, False, id="conflict"),
])
def test_squash_docs_seat_approval(setup, monkeypatch, rework, subjects, comment_only, clean, approved):
    team = setup
    monkeypatch.setattr(cl, "squash_member_subjects", lambda team, origin, key: subjects)
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", lambda *args: "change" if rework else None)
    monkeypatch.setattr(cl.codeteam_jj, "would_merge", lambda *args, **kwargs: SimpleNamespace(clean=clean, paths=[]))
    monkeypatch.setattr(cl, "comment_only_squash", lambda *args, **kwargs: comment_only)
    cl.cmd_squash(team, SimpleNamespace(zone="app", message=None, fixes=[]))
    path = team.dir / "approvals/new.json"
    assert path.exists() is approved
    ready = [call.args[2] for call in team.notify.call_args_list if call.args[:2] == ("builder", "READY")]
    if approved:
        assert json.loads(path.read_text())["how"] == "docs-seat"
        assert len(ready) == 1 and "land it now" in ready[0]
    else:
        assert ready == []


@pytest.mark.parametrize("zones,comment_only,expected", [
    pytest.param(["app"], False, "crosses no zone: land it now", id="own-zone"),
    pytest.param(["app", "other"], False, "crosses zones", id="other-zone"),
    pytest.param(["app", "other"], True, "crosses no zone: land it now", id="comments-only"),
])
def test_approve_ready_landing_scope(setup, monkeypatch, zones, comment_only, expected):
    team = setup
    monkeypatch.setattr(cl, "reach", lambda *args, **kwargs: zones)
    monkeypatch.setattr(cl, "comment_only_squash", lambda *args, **kwargs: comment_only)
    cl.cmd_approve(team, SimpleNamespace(change="change", commit="new"))
    ready = [call.args[2] for call in team.notify.call_args_list if call.args[:2] == ("builder", "READY")]
    assert len(ready) == 1
    assert expected in ready[0]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
