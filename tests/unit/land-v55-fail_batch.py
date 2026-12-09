"""Failure attribution, reset, and re-landing of survivors."""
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


@pytest.mark.parametrize("history,failed,back,check_again,already_rechecked", [
    pytest.param("jj", None, True, False, False, id="no-failed-steps"),
    pytest.param("jj", ["compile app", "test app", "compile lib"], True, True, False, id="checks-and-test-member-back"),
    pytest.param("jj", ["test app"], True, False, False, id="test-member-back"),
    pytest.param("jj", ["compile app"], False, False, False, id="check-no-member-back"),
    pytest.param("jj", ["compile app"], True, False, True, id="rechecked-compile-fails-again"),
    pytest.param("ccwuji", ["test app"], True, False, False, id="ccwuji-test-member-back"),
    pytest.param("ccwuji", ["compile app", "test app", "compile lib"], True, False, False, id="ccwuji-checks-member-back"),
])
def test_failing_member_gets_only_its_failure_and_rest_lands_again(setup, capsys, monkeypatch, history, failed, back,
                                                                    check_again, already_rechecked):
    team, rec, rest = setup
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: history)
    if already_rechecked:
        rec["g7_check_again"] = True
    rec["g7"] = [{"step": "compile app", "command": "check app"},
                 {"step": "test app", "command": "test app"},
                 {"step": "compile lib", "command": "check lib"}]
    if failed is not None:
        rec["g7_failed"] = failed
    if not back:
        cl.failing_members.return_value = ({}, [])
        rest["batch"] = [{"change_id": m["change_id"], "zone": m["zone"]} for m in rec["batch"]]
    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad"], Path("/cfg"))
    output = capsys.readouterr().out
    if back:
        team.notify.assert_called_once_with("coord-app", "REQUEST", "A failed: app/a.py:3 bad; it comes back to the zone with the same change ID to fix and squash again")
        assert "failed A: integration back on BASE; back to zone/app" in output
        cl.drop_approval.assert_called_once_with(team, "app", "cA")
        cl.land_batch.assert_called_once_with(team, ["B", "C"], Path("/cfg"), zones={"B": "lib", "C": "web"})
    else:
        cl.land_batch.assert_called_once_with(team, ["A", "B", "C"], Path("/cfg"), zones={"A": "app", "B": "lib", "C": "web"})
    cl.off_path_failure.assert_not_called()
    if history == "ccwuji":
        # The rest waits for a full G7 on its new tip (SPEC v5.5 §11, What a publish runs): no recheck list, no publish.
        cl.wait_for_verdict.assert_called_once_with(team, None, rest, Path("/integration"), Path("/cfg"), "land-verdict")
        assert "g7_check_again" not in rest
        assert "G7 step" not in output
        cl.publish_batch.assert_not_called()
        cl.publish_landing.assert_not_called()
        return
    saved = cl.save_record.call_args.args[1]
    if check_again:
        assert saved.get("g7") == [{"step": "compile app", "command": "check app"},
                               {"step": "compile lib", "command": "check lib"}]
        assert saved["g7_check_again"] is True
        assert "--- G7 step 1 of 2: compile app ---" in output
        assert "--- G7 step 2 of 2: compile lib ---" in output
        cl.publish_batch.assert_not_called()
        cl.publish_landing.assert_not_called()
    else:
        assert not saved.get("g7_check_again", False)
        cl.publish_batch.assert_called_once_with(team, rest, Path("/integration"), Path("/cfg"))
    cl.wait_for_verdict.assert_not_called()


@pytest.mark.parametrize("history", ["jj", "ccwuji"])
def test_one_survivor_lands_again_as_single(setup, monkeypatch, history):
    team, rec, rest = setup
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: history)
    cl.failing_members.return_value = ({"A": ["app/a.py:3 bad"], "B": ["lib/b.py:9 bad"]}, [])
    single = {"change_id": "C", "zone": "web", "base": "BASE"}
    cl.land_batch.return_value = (Path("/integration"), single)
    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad", "lib/b.py:9 bad"], Path("/cfg"))
    if history == "ccwuji":
        cl.wait_for_verdict.assert_called_once_with(team, "C", single, Path("/integration"), Path("/cfg"), "land-verdict")
        cl.publish_landing.assert_not_called()
    else:
        cl.publish_landing.assert_called_once_with(team, "C", single, Path("/integration"), Path("/cfg"))
        cl.wait_for_verdict.assert_not_called()
    assert cl.drop_approval.call_args_list == [call(team, "app", "cA"), call(team, "lib", "cB")]
    cl.publish_batch.assert_not_called()


def test_set_partner_keeps_its_approval(setup):
    team, rec, rest = setup
    for member in rec["batch"][:2]:
        member["v55_set"] = "pair"
    cl.failing_members.return_value = ({"A": ["app/a.py:3 bad"], "B": []}, [])
    cl.fail_batch(team, rec, Path("/integration"), ["app/a.py:3 bad"], Path("/cfg"))
    cl.drop_approval.assert_called_once_with(team, "app", "cA")


@pytest.mark.parametrize("history", ["jj", "ccwuji"])
def test_unowned_failure_on_single_landing(setup, monkeypatch, history):
    # Under jj G7 failed on this tree, so publish_landing gets no g7_passed and records no ccjin-proven; under ccwuji
    # the base run decides (off_path_failure, SPEC v5.5 §11 "What a publish runs").
    team, _, _ = setup
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: history)
    rec = {"base": "BASE", "change_id": "A", "commit": "cA", "zone": "app"}
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=["lib/b.py:9 bad"]))
    cl.failing_members.return_value = ({}, [])
    cl.fail_landing(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    if history == "ccwuji":
        cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict")
        cl.publish_landing.assert_not_called()
    else:
        assert cl.publish_landing.call_args_list == [call(team, "A", rec, Path("/integration"), Path("/cfg"))]
        cl.off_path_failure.assert_not_called()
    cl.drop_approval.assert_not_called()


def test_unowned_failure_on_batch_under_ccwuji_goes_to_the_base_run(setup, monkeypatch):
    team, rec, _ = setup
    monkeypatch.setattr(cl.codeteam_jj, "history", lambda: "ccwuji")
    cl.failing_members.return_value = ({}, [])
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict")
    for fake in (cl.reset_batch, cl.land_batch, cl.drop_approval, cl.publish_batch, team.notify):
        fake.assert_not_called()


def test_ccwuji_failed_batch_left_half_written_recovers(setup, monkeypatch, tmp_path):
    # The record an earlier fail_batch left when its back-out raised: integration already on the base, LANDING_FILE
    # still there. Run again, the whole batch goes back in one reset onto the base (SPEC v5.5 §11, To the base).
    team, _, _ = setup
    team.dir, team.integration = tmp_path, "integration"
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "cA", "zone": "app", "position": "P1"},
                                     {"change_id": "B", "commit": "cB", "zone": "lib", "position": "P2"}]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")

    def back_out(folder, integration, origin, config):
        if origin != "BASE":
            raise cl.codeteam_jj.JjError(f"ccwuji back-out left integration at BASE, not at {origin}")
        return "BASE"
    reset = Mock(side_effect=back_out)
    jj = SimpleNamespace(history=lambda: "ccwuji", reset_integration=reset, JjError=cl.codeteam_jj.JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "reset_batch", real_reset_batch)
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "reland_rest", Mock())
    cl.failing_members.return_value = ({"B": ["lib/b.py:9 bad"]}, [])
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    assert [c.args[2] for c in reset.call_args_list] == ["BASE"]
    cl.record_positions.assert_called_once_with(team, {"refs/heads/integration": "BASE"}, "land-verdict")
    assert not (tmp_path / cl.LANDING_FILE).exists()
    cl.drop_approval.assert_called_once_with(team, "lib", "cB")
    assert team.notify.call_args.args[:2] == ("coord-lib", "REQUEST")
    assert cl.reland_rest.call_args.args[1] == [rec["batch"][0]]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
