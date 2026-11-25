"""Approval and failed-verdict behavior through the v5.5 commands."""
import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

existing = importlib.import_module("land-v55-landing")
landing = existing.landing
invoke = existing.invoke
squash = existing.squash
pending = existing.pending
reset_answers = existing.reset_answers


def test_approve_then_land_by_commit(landing):
    squash(landing)
    landing.answers[("log", "--no-graph", "-r", "currentcommit", "-T", 'change_id ++ " " ++ commit_id ++ "\\n"')] = "fullchange currentcommit\n"
    landing.answers[("new", "integration", "currentcommit", "--no-edit", "-m", "land fullchange (zone/app)")] = "Created new commit mergeid merge\n"
    landing.answers[("log", "--no-graph", "-r", "mergeid", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"')] = "clean\n"
    landing.answers[("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')] = "mergecommit\n"

    assert invoke(landing, "approve", "currentcommit", "currentcommit") == 0
    approval = landing.team.dir / "approvals" / "currentcommit.json"
    assert approval.is_file()
    record = json.loads(approval.read_text())
    assert record["commit_id"] == "currentcommit"
    assert record["zone"] == "app"
    assert not (landing.team.dir / "approvals" / "fullchange.json").exists()
    assert invoke(landing, "land-change", "currentcommit") == 0
    assert json.loads((landing.team.dir / "v55-landing.json").read_text())["commit"] == "currentcommit"


def test_fail_then_land_all_leaves_squash_out(landing, capsys):
    squash(landing)
    assert invoke(landing, "approve", "X", "currentcommit") == 0
    pending(landing)
    reset_answers(landing)
    landing.answers[("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')] = "baseold\n"
    landing.answers[("new", "integration", "currentcommit", "--no-edit", "-m", "land fullchange (zone/app)")] = "Created new commit mergeid merge\n"
    landing.answers[("log", "--no-graph", "-r", "mergeid", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"')] = "clean\n"
    assert invoke(landing, "land-verdict", "fail", "--failure", "app/a.py:1 broke") == 0
    capsys.readouterr()

    result = invoke(landing, "land-change", "--all")
    assert capsys.readouterr().out == "nothing to land: no approved squash waits\n"
    assert result == 0
    assert not (landing.team.dir / "v55-landing.json").exists()


def test_fail_then_withdraw_records_no_approval(landing):
    squash(landing)
    assert invoke(landing, "approve", "X", "currentcommit") == 0
    pending(landing)
    reset_answers(landing)
    assert invoke(landing, "land-verdict", "fail", "--failure", "app/a.py:1 broke") == 0

    assert invoke(landing, "squash-withdraw", "app", "--reason", "failed at G7") == 0
    record = json.loads((landing.team.dir / "withdrawn" / "fullchange.json").read_text())
    assert (record["commit_id"], record["approved"]) == ("currentcommit", None)


def test_batch_publication_preserves_other_approval_of_member_zone(tmp_path, monkeypatch):
    cl = importlib.import_module("land-v55-setup").load_entry("cl_batch_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
    team = SimpleNamespace(dir=tmp_path, m={"base": "main"}, integration="integration")
    approvals = tmp_path / "approvals"
    approvals.mkdir()
    (approvals / "A1.json").write_text(json.dumps({"commit_id": "A1", "zone": "app", "how": "review"}))
    (approvals / "A2.json").write_text(json.dumps({"commit_id": "A2", "zone": "app", "how": "waiting"}))
    rec = {"base": "BASE", "time": "TIME", "batch": [
        {"change_id": "A", "zone": "app", "position": "P1", "commit": "A1"}]}
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TARGET"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "publish_landing", Mock())

    cl.publish_batch(team, rec, tmp_path, tmp_path)

    assert json.loads((approvals / "A1.json").read_text()) == {
        "commit_id": "A1", "zone": "app", "how": "review", "published": True}
    assert json.loads((approvals / "A2.json").read_text()) == {
        "commit_id": "A2", "zone": "app", "how": "waiting"}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
