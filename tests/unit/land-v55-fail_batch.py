"""Failure attribution, reset, and re-landing of survivors."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_fail_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
real_reset_batch = cl.reset_batch


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), zones={}, notify=Mock(), c=lambda role, default: "orc-session")
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "cA", "zone": "app"}, {"change_id": "B", "commit": "cB", "zone": "lib"},
                                     {"change_id": "C", "commit": "cC", "zone": "web"}]}
    rest = {"base": "BASE", "batch": [{"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: team.c("orchestrator", "orc") if zone == "orc" else "coord-" + zone)
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=({"A": ["app/a.py:3 bad"]}, [])), raising=False)
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value="outside"))
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(Path("/integration"), rest)), raising=False)
    monkeypatch.setattr(cl, "wait_for_verdict", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "save_record", Mock())
    monkeypatch.setattr(cl, "drop_approval", Mock())
    monkeypatch.setattr(cl, "off_path_failure", Mock(), raising=False)
    return team, rec, rest


@pytest.mark.parametrize("failed", [
    pytest.param(["test app"], id="ccwuji-test-member-back"),
    pytest.param(["compile app", "test app", "compile lib"], id="ccwuji-checks-member-back"),
])
def test_failing_member_gets_only_its_failure_and_rest_lands_again(setup, capsys, failed):
    team, rec, rest = setup
    rec["g7"] = [{"step": "compile app", "command": "check app"},
                 {"step": "test app", "command": "test app"},
                 {"step": "compile lib", "command": "check lib"}]
    rec["g7_failed"] = failed
    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad"])
    output = capsys.readouterr().out
    team.notify.assert_called_once_with("coord-app", "REQUEST", "A failed: app/a.py:3 bad; it comes back to the zone with the same change ID to fix and squash again")
    assert "failed A: integration back on BASE; back to zone/app" in output
    cl.drop_approval.assert_called_once_with(team, "app", "cA")
    cl.land_batch.assert_called_once_with(team, ["B", "C"], zones={"B": "lib", "C": "web"})
    cl.off_path_failure.assert_not_called()
    # The rest waits for a full G7 on its new tip (SPEC v5.5 §11, What a publish runs): no recheck list, no publish.
    cl.wait_for_verdict.assert_called_once_with(team, None, rest, Path("/integration"), "land-verdict")
    assert "g7_check_again" not in rest
    assert "G7 step" not in output
    cl.publish_batch.assert_not_called()
    cl.publish_landing.assert_not_called()


def test_one_survivor_lands_again_as_single(setup):
    team, rec, rest = setup
    cl.failing_members.return_value = ({"A": ["app/a.py:3 bad"], "B": ["lib/b.py:9 bad"]}, [])
    single = {"change_id": "C", "zone": "web", "base": "BASE"}
    cl.land_batch.return_value = (Path("/integration"), single)
    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad", "lib/b.py:9 bad"])
    cl.wait_for_verdict.assert_called_once_with(team, "C", single, Path("/integration"), "land-verdict")
    cl.publish_landing.assert_not_called()
    assert cl.drop_approval.call_args_list == [call(team, "app", "cA"), call(team, "lib", "cB")]
    cl.publish_batch.assert_not_called()


def test_ccwuji_failed_batch_left_half_written_recovers(setup, monkeypatch, tmp_path):
    # The record an earlier fail_batch left when its back-out raised: integration already on the base, LANDING_FILE
    # still there. Run again, the whole batch goes back in one reset onto the base (SPEC v5.5 §11, To the base).
    team, _, _ = setup
    team.dir, team.integration = tmp_path, "integration"
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "cA", "zone": "app", "position": "P1"},
                                     {"change_id": "B", "commit": "cB", "zone": "lib", "position": "P2"}]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")

    def back_out(folder, integration, origin):
        if origin != "BASE":
            raise cl.codeteam_jj.JjError(f"ccwuji back-out left integration at BASE, not at {origin}")
        return "BASE"
    reset = Mock(side_effect=back_out)
    jj = SimpleNamespace(reset_integration=reset, JjError=cl.codeteam_jj.JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "reset_batch", real_reset_batch)
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "reland_rest", Mock())
    cl.failing_members.return_value = ({"B": ["lib/b.py:9 bad"]}, [])
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"])
    assert [c.args[2] for c in reset.call_args_list] == ["BASE"]
    cl.record_positions.assert_called_once_with(team, {"refs/heads/integration": "BASE"}, "land-verdict")
    assert not (tmp_path / cl.LANDING_FILE).exists()
    cl.drop_approval.assert_called_once_with(team, "lib", "cB")
    assert team.notify.call_args.args[:2] == ("coord-lib", "REQUEST")
    assert cl.reland_rest.call_args.args[1] == [rec["batch"][0]]


@pytest.mark.parametrize("covered", [False, True], ids=["no-check", "partner-in-cover"])
def test_failing_members_include_set_partners(monkeypatch, tmp_path, covered):
    team = SimpleNamespace(zones={"app": ["app"], "lib": ["lib"], "web": ["web"], "ops": ["ops"]},
                           repo=tmp_path, root=tmp_path, dir=tmp_path, m={}, cfg={}, manifest=tmp_path / "team.toml")
    rec = {"batch": [{"change_id": "A", "commit": "cA", "zone": "app", "v55_set": "bundle"},
                     {"change_id": "B", "commit": "cB", "zone": "lib", "v55_set": "bundle"},
                     {"change_id": "C", "commit": "cC", "zone": "web"},
                     {"change_id": "D", "commit": "cD", "zone": "ops", "v55_set": "other"}]}
    monkeypatch.setattr(cl, "find_tool", lambda name: ("/ccjin" if covered else None, None))
    if covered:
        rec["g7_failures"] = [{"check": "lib-check", "tests": []}]
        def run(args, **kwargs):
            if args[0] == "git":
                paths = {"cA": "app/a.py", "cB": "lib/b.py", "cC": "web/c.py", "cD": "ops/d.py"}
                return SimpleNamespace(stdout=paths[args[-1]], returncode=0)
            return SimpleNamespace(stdout=json.dumps({"checks": [{"id": "lib-check", "covers": ["lib"]}]}), returncode=0)
        monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.failing_members(team, tmp_path, rec, ["app/a.py:3 bad"]) == (
        {"A": ["app/a.py:3 bad"], "B": []}, [])


def test_fail_batch_set_partner_keeps_approval(setup, monkeypatch):
    team, rec, _ = setup
    rec["batch"][0]["v55_set"] = "bundle"
    rec["batch"][1]["v55_set"] = "bundle"
    cl.failing_members.return_value = ({"A": ["app/a.py:3 bad"], "B": []}, [])
    monkeypatch.setattr(cl, "reland_rest", Mock(return_value=True))

    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad"])

    assert cl.drop_approval.call_args_list == [call(team, "app", "cA")]
    partner = [args for args in team.notify.call_args_list if args.args[0] == "coord-lib"]
    assert len(partner) == 1 and "bundle" in partner[0].args[2] and "A" in partner[0].args[2]
    assert cl.reland_rest.call_args.args[1] == [rec["batch"][2]]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
