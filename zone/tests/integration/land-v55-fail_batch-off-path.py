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
    team.real = {name: getattr(cl, name) for name in ("failing_members", "off_path_failure", "publish_batch", "save_record")}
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


@pytest.mark.parametrize("kind", ["batch", "single"])
def test_publish_retains_placeless_after_filing_error(setup, monkeypatch, tmp_path, capsys, kind):
    team, batch, _ = setup
    monkeypatch.undo()
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    for position, member in enumerate(batch["batch"]):
        member.update(position=position, changed=[])
    batch["time"] = "now"
    rec = batch if kind == "batch" else {**batch["batch"][0], "base": "BASE", "time": "now"}
    rec["g7_placeless"] = ["p1", "p2", "p3"]
    cl.save_record(tmp_path / cl.LANDING_FILE, rec)
    filed, failing = [], [True]

    def file_failure(team, landing, where, failure):
        if failing[0] and filed:
            raise RuntimeError("filing failed")
        filed.append((cl.landing_members(landing)[0]["change_id"], where, failure))

    monkeypatch.setattr(cl, "g7_fix_forward", file_failure)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    for name in ("integration_proven", "record_publish_evidence", "record_positions", "drop_taken_receipts",
                 "move_live_checkout", "mark_approval_published", "close_published_fixes", "file_held_findings",
                 "ask_review", "move_published_zones"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TIP"))
    if kind == "batch":
        cl.publish_batch(team, rec, tmp_path, tmp_path)
    else:
        cl.publish_landing(team, "A", rec, tmp_path, tmp_path)

    rows = [json.loads(line) for line in (tmp_path / cl.PUBLISHED_FILE).read_text().splitlines()]
    assert [row["change_id"] for row in rows] == (["A", "B", "C"] if kind == "batch" else ["A"])
    errors = capsys.readouterr().err.splitlines()
    assert errors and all("filing failed" in line for line in errors)
    assert filed == [("A", None, "p1")]
    failing[0] = False
    other = {"change_id": "other", "zone": "other"}
    cl.off_path_fix_forward(team, other, [])
    cl.off_path_fix_forward(team, other, [])
    assert filed == [("A", None, "p1"), ("A", None, "p2"), ("A", None, "p3")]


def test_publish_batch_files_placeless_before_member_error(setup, monkeypatch, tmp_path):
    team, rec, _ = setup
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    rec["time"] = "now"
    rec["g7_placeless"] = ["boom: segfault in runner"]
    monkeypatch.setattr(cl, "publish_batch", team.real["publish_batch"])
    monkeypatch.setattr(cl, "save_record", team.real["save_record"])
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


@pytest.fixture
def real(setup, monkeypatch, tmp_path):
    """land's own code for real, with save_record writing into tmp_path; publish's neighbours faked."""
    team, batch, _ = setup
    monkeypatch.undo()
    team.dir, team.m, team.integration = tmp_path, {}, "integration"
    for position, member in enumerate(batch["batch"]):
        member.update(position=position, changed=[])
    batch["time"] = "now"
    team.real.update(reset_landing=cl.reset_landing, reset_batch=cl.reset_batch)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "BASE"}))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    for name in ("integration_proven", "record_publish_evidence", "record_positions", "drop_taken_receipts",
                 "move_live_checkout", "mark_approval_published", "close_published_fixes", "file_held_findings",
                 "ask_review", "move_published_zones", "g7_fix_forward"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl, "reset_landing", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="TIP"))
    return team, batch


def owed_failures(team):
    path = team.dir / cl.OWED_FILE
    return [entry["failures"] for entry in json.loads(path.read_text())] if path.exists() else []


@pytest.mark.parametrize("kind, refusal", [("single", "sent-back"), ("single", "base-moved"), ("batch", "base-moved"),
                                           ("batch", "all-left")],
                         ids=["landing-sent-back", "landing-base-moved", "batch-base-moved", "batch-all-left"])
def test_refusal_keeps_placeless_when_filing_raises(real, monkeypatch, capsys, kind, refusal):
    team, batch = real
    rec = batch if kind == "batch" else {**batch["batch"][0], "base": "BASE", "time": "now"}
    rec["g7_placeless"] = ["p1", "p2"]
    cl.g7_fix_forward.side_effect = RuntimeError("filing failed")
    left = {"sent-back": [rec], "all-left": batch["batch"]}.get(refusal, [])
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=left))
    if refusal == "base-moved":
        cl.codeteam_jj.publish.side_effect = cl.codeteam_jj.PublishRefused("main", "BASE", "MOVED")
    with pytest.raises(SystemExit) as exit_:
        if kind == "batch":
            cl.publish_batch(team, rec, team.dir, team.dir)
        else:
            cl.publish_landing(team, "A", rec, team.dir, team.dir)
    assert exit_.value.code == 3
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 2
    assert errors[0].startswith("placeless G7 failures not filed:") and "filing failed" in errors[0]
    assert errors[1].startswith("publish refused:")
    assert owed_failures(team) == [["p1", "p2"]]


def test_note_raise_after_unlink_keeps_placeless_owed(real, monkeypatch):
    team, batch = real
    rec = {**batch["batch"][0], "base": "BASE", "time": "now", "g7_placeless": ["p1"]}
    cl.save_record(team.dir / cl.LANDING_FILE, rec)
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    monkeypatch.setattr(cl, "reach", Mock(return_value=["lib"]))
    team.notify = Mock(side_effect=RuntimeError("notify down"))
    with pytest.raises(RuntimeError, match="notify down"):
        cl.publish_landing(team, "A", rec, team.dir, team.dir)
    assert not (team.dir / cl.LANDING_FILE).exists()
    assert owed_failures(team) == [["p1"]]


def test_owed_after_crash_files_each_once(real):
    team, batch = real
    landing = {**batch["batch"][0], "base": "BASE", "time": "now"}
    cl.save_record(team.dir / cl.OWED_FILE, [{"landing": landing, "failures": ["p1", "p2"]}])
    rec = {**landing, "g7_placeless": ["p1", "p2"]}
    cl.save_record(team.dir / cl.LANDING_FILE, rec)
    cl.off_path_fix_forward(team, rec, [])
    assert [(call.args[2], call.args[3]) for call in cl.g7_fix_forward.call_args_list] == [(None, "p1"), (None, "p2")]


@pytest.fixture
def resets(real, monkeypatch):
    """real, with reset_landing and reset_batch real too (reset_onto faked) and rec saved waiting in LANDING_FILE."""
    team, batch = real
    for name in ("reset_landing", "reset_batch"):
        monkeypatch.setattr(cl, name, team.real[name])
    monkeypatch.setattr(cl, "reset_onto", Mock(return_value="BASE"))
    monkeypatch.setattr(cl, "drop_approval", Mock())
    single = {**batch["batch"][0], "base": "BASE", "time": "now"}

    def waiting(rec, placeless):
        rec["g7_placeless"] = placeless
        cl.save_record(team.dir / cl.LANDING_FILE, rec)
        return rec
    return team, batch, single, waiting


@pytest.mark.parametrize("path", ["fail_batch-reland-raises", "without-reland-raises"])
def test_reset_owes_carried_placeless(resets, monkeypatch, path):
    team, batch, _, waiting = resets
    rec = waiting(batch, ["p1"])
    monkeypatch.setattr(cl, "land_batch", Mock(side_effect=RuntimeError("land down")))
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[batch["batch"][0]]))
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(["app/a.py:3 bad"], [])))
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=({"A": ["app/a.py:3 bad"]}, [])))
    with pytest.raises(RuntimeError, match="land down"):
        if path == "fail_batch-reland-raises":
            cl.fail_batch(team, rec, team.dir, ["app/a.py:3 bad"], team.dir)
        else:
            cl.publish_batch(team, rec, team.dir, team.dir)
    assert owed_failures(team) == [["p1"]]


@pytest.mark.parametrize("path", ["fail_landing-owned", "fail_batch-no-rest"])
def test_send_back_catches_filing_and_keeps_owed(resets, monkeypatch, capsys, path):
    team, batch, single, waiting = resets
    cl.g7_fix_forward.side_effect = RuntimeError("filing failed")
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(["app/a.py:3 bad"], [])))
    owned = {"A": ["app/a.py:3 bad"], "B": ["lib/b.py:9 bad"], "C": ["web/c.py:7 bad"]}
    monkeypatch.setattr(cl, "failing_members", Mock(return_value=(owned, [])))
    if path == "fail_landing-owned":
        cl.fail_landing(team, waiting(single, ["p1"]), team.dir, ["app/a.py:3 bad"], team.dir)
    else:
        cl.fail_batch(team, waiting(batch, ["p1"]), team.dir, ["app/a.py:3 bad"], team.dir)
    errors = capsys.readouterr().err.splitlines()
    assert len(errors) == 1 and errors[0].startswith("placeless G7 failures not filed:")
    assert owed_failures(team) == [["p1"]]


def test_carried_placeless_met_again_filed_once(resets, monkeypatch):
    team, _, single, waiting = resets
    team.repo = team.dir
    entry ={"step": "unit", "check": None, "tests": ["t1"]}
    rec = waiting({**single, "g7_failures": [entry]}, ["p1"])
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=([], ["p1"])))
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=False))
    monkeypatch.setattr(cl, "rerun_g7_steps", Mock())
    monkeypatch.setattr(cl, "failing_entries", lambda asked, results: asked)
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(team.dir, {**single, "position": "P2"})))
    monkeypatch.setattr(cl, "out", Mock(return_value="TREE"))
    monkeypatch.setattr(cl, "recommit_g7_receipts", Mock())
    monkeypatch.setattr(cl, "publish_landing", Mock())
    cl.fail_landing(team, rec, team.dir, ["p1"], team.dir)
    cl.publish_landing.assert_called_once()
    assert [(call.args[2], call.args[3]) for call in cl.g7_fix_forward.call_args_list] == [(None, "p1")]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
