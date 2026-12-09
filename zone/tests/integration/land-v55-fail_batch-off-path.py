"""A failure no squash owns goes to the base run (off_path_failure), from fail_landing and fail_batch."""
import importlib
import json
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_fail_batch", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), zones={}, notify=Mock(), c=lambda role, default: "orc-session")
    team.real = {name: getattr(cl, name) for name in ("failing_members", "off_path_failure", "publish_batch")}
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


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_single_landing(setup, monkeypatch, placed):
    # The base run decides (off_path_failure, SPEC v5.5 §11 "What a publish runs").
    team, _, _ = setup
    rec = {"base": "BASE", "change_id": "A", "commit": "cA", "zone": "app"}
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_landing(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict", unowned)
    cl.publish_landing.assert_not_called()
    cl.drop_approval.assert_not_called()


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_batch_under_ccwuji_goes_to_the_base_run(setup, monkeypatch, placed):
    team, rec, _ = setup
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"], Path("/cfg"))
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"), "land-verdict", unowned)
    for fake in (cl.reset_batch, cl.land_batch, cl.drop_approval, cl.publish_batch, team.notify):
        fake.assert_not_called()


@pytest.mark.parametrize("scenario", ["rest-passes", "single-sent-back", "all-sent-back", "rest-fails-on-base"])
def test_placeless_failure_filed_once(setup, monkeypatch, tmp_path, scenario):
    team, rec, rest = setup
    for name, function in team.real.items():
        monkeypatch.setattr(cl, name, function)
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    rest["time"] = "now"
    for member in rest["batch"]:
        member["commit"] = "c" + member["change_id"]
    monkeypatch.setattr(cl, "specific_owner", lambda team, path: {"app/a.py": "app", "lib/b.py": "lib", "web/c.py": "web"}[path])
    monkeypatch.setattr(cl, "reset_landing", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "g7_fix_forward", Mock())
    monkeypatch.setattr(cl, "base_run", Mock(return_value=([], False)))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    for name in ("integration_proven", "record_publish_evidence", "record_positions", "drop_taken_receipts",
                 "move_live_checkout", "mark_approval_published"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TIP"))
    folder, cfg = Path("/integration"), Path("/cfg")
    placeless = "boom: segfault in runner"
    failures = ["app/a.py:3 bad", placeless]
    if scenario == "single-sent-back":
        cl.fail_landing(team, rec["batch"][0], folder, failures, cfg)
    else:
        if scenario == "all-sent-back":
            failures += ["lib/b.py:9 bad", "web/c.py:7 bad"]
        cl.fail_batch(team, rec, folder, failures, cfg)

    sent_back = [call.args[1] for call in cl.drop_approval.call_args_list]
    assert sent_back == ({"single-sent-back": ["app"], "all-sent-back": ["app", "lib", "web"]}.get(scenario, ["app"]))
    cl.base_run.assert_not_called()
    if scenario in ("rest-passes", "rest-fails-on-base"):
        cl.g7_fix_forward.assert_not_called()
        cl.land_batch.assert_called_once_with(team, ["B", "C"], cfg, zones={"B": "lib", "C": "web"})
        cl.wait_for_verdict.assert_called_once()
        landed = cl.wait_for_verdict.call_args.args[2]
        if scenario == "rest-passes":
            cl.publish_batch(team, landed, folder, cfg, g7_passed=True)
        else:
            cl.fail_batch(team, landed, folder, [placeless], cfg)
            cl.base_run.assert_called_once()
        cl.codeteam_jj.publish.assert_called()
    else:
        cl.land_batch.assert_not_called()
    assert [(call.args[2], call.args[3]) for call in cl.g7_fix_forward.call_args_list] == [(None, placeless)]


def test_off_path_fix_forward_resumes_after_filing_error(setup, monkeypatch, tmp_path):
    team, rec, _ = setup
    monkeypatch.undo()
    team.dir = tmp_path
    for position, member in enumerate(rec["batch"]):
        member["position"] = position
    rec["g7_placeless"] = ["p1", "p2", "p3"]
    path = tmp_path / cl.LANDING_FILE
    cl.save_record(path, rec)
    filing = Mock(side_effect=[None, OSError("filing failed")])
    monkeypatch.setattr(cl, "g7_fix_forward", filing)

    with pytest.raises(OSError, match="filing failed"):
        cl.off_path_fix_forward(team, rec, [])
    assert [(call.args[2], call.args[3]) for call in filing.call_args_list] == [(None, "p1"), (None, "p2")]
    assert rec.get("g7_placeless") == ["p2", "p3"]
    saved = json.loads(path.read_text())
    assert saved["g7_placeless"] == ["p2", "p3"]

    filing.reset_mock(side_effect=True)
    cl.off_path_fix_forward(team, saved, [])
    assert [(call.args[2], call.args[3]) for call in filing.call_args_list] == [(None, "p2"), (None, "p3")]
    assert "g7_placeless" not in saved
    assert "g7_placeless" not in json.loads(path.read_text())


def test_publish_batch_files_placeless_before_member_error(setup, monkeypatch, tmp_path):
    team, rec, _ = setup
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    rec["time"] = "now"
    rec["g7_placeless"] = ["boom: segfault in runner"]
    monkeypatch.setattr(cl, "publish_batch", team.real["publish_batch"])
    monkeypatch.setattr(cl, "g7_fix_forward", Mock())
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    for name in ("integration_proven", "record_publish_evidence", "record_positions", "drop_taken_receipts",
                 "move_live_checkout", "mark_approval_published"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TIP"))
    cl.publish_landing.side_effect = RuntimeError("member failed")

    with pytest.raises(RuntimeError, match="member failed"):
        cl.publish_batch(team, rec, Path("/integration"), Path("/cfg"), g7_passed=True)
    cl.g7_fix_forward.assert_called_once_with(team, rec, None, "boom: segfault in runner")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
