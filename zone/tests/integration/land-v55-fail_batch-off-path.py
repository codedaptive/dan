"""G7 off-path routing and placeless filing."""
import importlib
import json
import os
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

support = importlib.import_module("land-v55-placeless-setup")
cl, setup = support.cl, support.setup
cover_support = importlib.import_module("land-v55-setup")
cover_landing, cover_ccjin = cover_support.cover_landing, cover_support.cover_ccjin
no_seat = cover_support.no_seat
pytestmark = [pytest.mark.usefixtures("no_seat"),
              pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")]


@pytest.mark.parametrize("failures", [pytest.param(["a/file:1 bad", "b/file:1 bad"], id="mixed-check-cover")])
def test_fail_batch_respects_check_cover(cover_landing, cover_ccjin, failures):
    land, team, folder, rec, squashes = cover_landing(("a", "b"))
    rec["g7"] = [{"step": "ccjin", "command": f"{cover_ccjin} run --level integration b/file"}]
    rec["g7_failures"] = [{"step": "ccjin", "check": "X", "tests": []}]
    (team.dir / land.LANDING_FILE).write_text(json.dumps(rec))

    land.fail_batch(team, rec, folder, failures)

    requests = [c.args[0] for c in team.notify.call_args_list if c.args[1] == "REQUEST"]
    assert "Coord-a" not in requests
    assert "Coord-b" in requests
    assert land.approved_commit(team, "a", squashes["a"]["commit"]) == squashes["a"]["commit"]
    assert land.approved_commit(team, "b", squashes["b"]["commit"]) is None


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_single_landing(setup, monkeypatch, placed):
    # The base run decides (off_path_failure, SPEC v5.5 §11 "What a publish runs").
    team, _, _ = setup
    rec = {"base": "BASE", "change_id": "A", "commit": "cA", "zone": "app"}
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_landing(team, rec, Path("/integration"), ["lib/b.py:9 bad"])
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), "land-verdict", unowned, [])
    cl.publish_landing.assert_not_called()
    cl.drop_approval.assert_not_called()


@pytest.mark.parametrize("placed", [True, False], ids=["unmatched", "nothing-placed"])
def test_unowned_failure_on_batch_under_ccwuji_goes_to_the_base_run(setup, monkeypatch, placed):
    team, rec, _ = setup
    unowned = ["lib/b.py:9 bad"] if placed else []
    monkeypatch.setattr(cl, "placed_failures", Mock(return_value=(unowned, [])))
    cl.failing_members.return_value = ({}, unowned)
    cl.fail_batch(team, rec, Path("/integration"), ["lib/b.py:9 bad"])
    cl.off_path_failure.assert_called_once_with(team, rec, Path("/integration"), "land-verdict", unowned, [])
    for fake in (cl.reset_batch, cl.land_batch, cl.drop_approval, cl.publish_batch, team.notify):
        fake.assert_not_called()


@pytest.mark.parametrize("scenario", ["rest-passes", "single-sent-back", "all-sent-back", "rest-fails-on-base"])
def test_placeless_failure_filed_once(setup, monkeypatch, tmp_path, scenario):
    team, rec, rest = setup
    for name, function in team.real.items():
        monkeypatch.setattr(cl, name, function)
    team.dir, team.root, team.m, team.integration = tmp_path, tmp_path, {}, "integration"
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
    folder = Path("/integration")
    placeless = "boom: segfault in runner"
    failures = ["app/a.py:3 bad", placeless]
    if scenario == "single-sent-back":
        cl.fail_landing(team, rec["batch"][0], folder, failures)
    else:
        if scenario == "all-sent-back":
            failures += ["lib/b.py:9 bad", "web/c.py:7 bad"]
        cl.fail_batch(team, rec, folder, failures)

    sent_back = [call.args[1] for call in cl.drop_approval.call_args_list]
    assert sent_back == ({"single-sent-back": ["app"], "all-sent-back": ["app", "lib", "web"]}.get(scenario, ["app"]))
    cl.base_run.assert_not_called()
    if scenario in ("rest-passes", "rest-fails-on-base"):
        cl.g7_fix_forward.assert_not_called()
        cl.land_batch.assert_called_once_with(team, ["B", "C"], zones={"B": "lib", "C": "web"})
        cl.wait_for_verdict.assert_called_once()
        landed = cl.wait_for_verdict.call_args.args[2]
        if scenario == "rest-passes":
            cl.publish_batch(team, landed, folder, g7_passed=True)
        else:
            cl.fail_batch(team, {**landed, "g7_failures": [{"step": "s", "check": None, "tests": []}]}, folder,
                          [placeless])
            cl.base_run.assert_called_once()
        cl.codeteam_jj.publish.assert_called()
    else:
        cl.land_batch.assert_not_called()
    assert [(call.args[2], call.args[3]) for call in cl.g7_fix_forward.call_args_list] == [(None, placeless)]


@pytest.mark.parametrize("kind", ["batch", "single"])
def test_publish_retains_placeless_after_filing_error(setup, monkeypatch, tmp_path, capsys, kind):
    team, batch, _ = setup
    monkeypatch.undo()
    team.dir, team.root, team.m, team.integration = tmp_path, tmp_path, {}, "integration"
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
        cl.publish_batch(team, rec, tmp_path)
    else:
        cl.publish_landing(team, "A", rec, tmp_path)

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
    team.dir, team.root, team.m, team.integration = tmp_path, tmp_path, {}, "integration"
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
        cl.publish_batch(team, rec, Path("/integration"), g7_passed=True)
    cl.g7_fix_forward.assert_called_once_with(team, rec, None, "boom: segfault in runner")

