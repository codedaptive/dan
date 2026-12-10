"""Approval and failed-verdict behavior through the v5.5 commands."""
import importlib
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = pytest.mark.usefixtures("no_seat")
existing = importlib.import_module("land-v55-landing")
landing = existing.landing
invoke = existing.invoke
squash = existing.squash
pending = existing.pending


def test_approve_then_land_by_commit(landing):
    squash(landing)
    landing.seam.revisions["currentcommit"] = ("fullchange", "currentcommit")

    assert invoke(landing, "approve", "currentcommit", "currentcommit") == 0
    approval = landing.team.dir / "approvals" / "currentcommit.json"
    assert approval.is_file()
    record = json.loads(approval.read_text())
    assert record["commit_id"] == "currentcommit"
    assert record["zone"] == "app"
    assert not (landing.team.dir / "approvals" / "fullchange.json").exists()
    assert invoke(landing, "land-change", "currentcommit") == 0
    assert json.loads((landing.team.dir / "v55-landing.json").read_text())["commit"] == "currentcommit"


@pytest.mark.parametrize("scenario,command,expected_exit,landed", [
    pytest.param("reapproved", ("land-change", "X"), 0, "B", id="reapproved-named"),
    pytest.param("reapproved", ("land-change", "--all"), 0, "B", id="reapproved-all"),
    pytest.param("backward", ("land-change", "X"), 3, None, id="backward-named"),
    pytest.param("backward", ("land-change", "--all"), 0, None, id="backward-all"),
    pytest.param("two-zone", ("land-change", "--all"), 0, "webcommit", id="backward-app-web-lands"),
    pytest.param("forward", ("land-change", "X"), 0, "C", id="forward-named"),
])
def test_land_change_respects_newest_approval(landing, scenario, command, expected_exit, landed):
    approvals = landing.team.dir / "approvals"
    squash(landing, commit="A")
    landing.seam.revisions["X"] = ("fullchange", "A")
    assert invoke(landing, "approve", "X", "A") == 0
    if scenario in ("reapproved", "backward", "two-zone"):
        squash(landing, commit="B")
        landing.seam.revisions["X"] = ("fullchange", "B")
        assert invoke(landing, "approve", "X", "B") == 0
    if scenario in ("backward", "two-zone"):
        squash(landing, commit="A")
        landing.seam.revisions["X"] = ("fullchange", "A")
        landing.commit_times["A"] = 0
        if scenario == "two-zone":
            squash(landing, zone="web", change="webchange", commit="webcommit")
            existing.approve_zone(landing, commit="webcommit", zone="web")
    elif scenario == "forward":
        squash(landing, commit="C")
        landing.seam.revisions["X"] = ("fullchange", "C")
        landing.commit_times["C"] = 4102444800

    before = json.loads((approvals / ("B.json" if scenario != "forward" else "A.json")).read_text())
    assert invoke(landing, *command) == expected_exit
    record = landing.team.dir / "v55-landing.json"
    if landed is None:
        assert not record.exists()
        assert json.loads((approvals / "B.json").read_text()) == before
        assert not (approvals / "A.json").exists()
    else:
        landing_record = json.loads(record.read_text())
        assert landing_record["commit"] == landed
        if scenario == "two-zone":
            assert landing_record["zone"] == "web"
            assert json.loads((approvals / "B.json").read_text()) == before
        assert json.loads((approvals / f"{landed}.json").read_text())["commit_id"] == landed
        assert not (approvals / "A.json").exists()


def test_fail_then_land_all_leaves_squash_out(landing, capsys):
    squash(landing)
    assert invoke(landing, "approve", "X", "currentcommit") == 0
    path = pending(landing)
    path.write_text(json.dumps({**json.loads(path.read_text()), "g7_failures": [{"step": "s", "check": None, "tests": []}]}))
    landing.seam.reset_position = "baseold"
    assert invoke(landing, "land-verdict", "fail", "--failure", "app/a.py:1 broke") == 0
    capsys.readouterr()

    result = invoke(landing, "land-change", "--all")
    assert capsys.readouterr().out == "nothing to land: no approved squash waits\n"
    assert result == 0
    assert not (landing.team.dir / "v55-landing.json").exists()


def test_fail_then_withdraw_records_no_approval(landing, monkeypatch):
    squash(landing)
    assert invoke(landing, "approve", "X", "currentcommit") == 0
    path = pending(landing)
    path.write_text(json.dumps({**json.loads(path.read_text()), "g7_failures": [{"step": "s", "check": None, "tests": []}]}))
    assert invoke(landing, "land-verdict", "fail", "--failure", "app/a.py:1 broke") == 0

    monkeypatch.setattr(existing.cl, "commit_on_base", lambda *args: False)  # the fixture's git answers 0 to every ancestry ask
    assert invoke(landing, "squash-withdraw", "app", "--reason", "failed at G7") == 0
    record = json.loads((landing.team.dir / "withdrawn" / "fullchange.json").read_text())
    assert (record["commit_id"], record["approved"]) == ("currentcommit", None)


def test_batch_publication_reworked_member_leaves_without_publishing(tmp_path, monkeypatch):
    cl = importlib.import_module("land-v55-setup").load_entry("cl_batch_approval", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
    team = SimpleNamespace(dir=tmp_path, m={"base": "main"}, integration="integration",
                           c=lambda key, default=None: default, notify=Mock())
    approvals = tmp_path / "approvals"
    cl.save_approval(team, "app", "A1", "review", None)
    cl.save_approval(team, "app", "A2", "review", "A1")
    assert not (approvals / "A1.json").exists()
    rec = {"base": "BASE", "time": "TIME", "batch": [
        {"change_id": "A", "zone": "app", "position": "P1", "commit": "A1"}]}
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TARGET"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "record_publish_evidence", Mock())
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "move_live_checkout", Mock())

    with pytest.raises(SystemExit) as exc:
        cl.publish_batch(team, rec, tmp_path)

    assert exc.value.code == 3
    cl.codeteam_jj.publish.assert_not_called()
    cl.reset_batch.assert_called_once_with(team, rec, tmp_path, origin="BASE", step="land-verdict")
    team.notify.assert_called_once()
    approval = json.loads((approvals / "A2.json").read_text())
    assert approval["commit_id"] == "A2"
    assert approval.get("published") is None


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
