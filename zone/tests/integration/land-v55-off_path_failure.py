"""A G7 failure traced to no squash (SPEC v5.5 §11 "What a publish runs", cases 1-3): rerun_g7_steps,
base_run and off_path_failure, with land's collaborators faked through the loaded script."""
import importlib
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_off_path_failure")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")
# The functions under test, taken before the team fixture fakes them as off_path_failure's collaborators; each reads
# its collaborators from cl at call time, so the fakes reach them.
rerun_g7_steps, base_run, off_path_failure = cl.rerun_g7_steps, cl.base_run, cl.off_path_failure
# save_record is watched but writes for real into the team's tmp folder: what is owed is read back from OWED_FILE.
real_save_record = cl.save_record

STEP = "ccjin integration (app)"
CCJIN_STEP = ("( export GROUP=integration CODETEAM_TEST_GROUP=integration; /opt/bin/ccjin run --level integration "
              "app/a.py\n)")
G7 = [{"step": "compile app", "command": "make check app"}, {"step": STEP, "command": CCJIN_STEP}]
PYTEST = {"step": STEP, "check": "cmd-pytest", "tests": ["t/test_a.py::test_bad"]}
LINT = {"step": STEP, "check": "cmd-lint", "tests": ["t/test_l.py::test_style"]}
BUILD = {"step": STEP, "check": "cmd-build", "tests": []}
COMPILE = {"step": "compile app", "check": None, "tests": []}
FOLDER = Path("/integration")


def proven(**checks):
    """`ccjin proven <commit> --json` as ccjin 0.4.0 prints it: one entry per check, failures by test name."""
    return json.dumps({"verb": "proven", "checks": [
        {"id": check, "kind": "command", "level": "integration", "verdict": verdict, "receipt": "e8d8",
         "failures": [{"name": name, "place": "", "message": "assert 1 == 2"} for name in names]}
        for check, (verdict, names) in checks.items()], "exit": 1})


def member(change_id, zone, position, **more):
    return {"change_id": change_id, "commit": f"c{change_id}", "zone": zone, "position": position, **more}


def batch(*members, **more):
    return {"batch": list(members), "position": members[-1]["position"], "base": "BASE", **more}


@pytest.fixture
def team(monkeypatch, tmp_path):
    monkeypatch.setattr(cl, "team_env", lambda team, group: {"GROUP": group})
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: f"Coord-{zone}")
    for name in ("reset_landing", "rerun_g7_steps", "land_batch", "wait_for_verdict", "publish_batch",
                 "publish_landing", "drop_approval", "hold_squash", "commit_receipts", "record_positions",
                 "base_run", "g7_fix_forward"):
        monkeypatch.setattr(cl, name, Mock(name=name))
    monkeypatch.setattr(cl, "save_record", Mock(name="save_record", wraps=real_save_record))
    cl.reset_landing.return_value = "BASE"
    return SimpleNamespace(dir=tmp_path, repo=Path("/repo"), integration="integration", manifest=Path("/team.toml"),
                           notify=Mock())


@pytest.mark.parametrize("entries, outcomes, expected_steps", [
    pytest.param([PYTEST, BUILD], ["FAIL"],
                 [(STEP, "/opt/bin/ccjin run --level integration cmd-pytest cmd-build")], id="ccjin-check-ids"),
    pytest.param([PYTEST, {**BUILD, "check": None}], ["FAIL"], [(STEP, CCJIN_STEP)], id="ccjin-whole-step"),
    pytest.param([COMPILE, PYTEST], ["PASS", "FAIL"],
                 [("compile app", "make check app"), (STEP, "/opt/bin/ccjin run --level integration cmd-pytest")],
                 id="recorded-step-passes"),
    pytest.param([COMPILE], ["FAIL"], [("compile app", "make check app")], id="recorded-step-fails"),
])
def test_rerun_g7_steps(team, monkeypatch, entries, outcomes, expected_steps):
    folder = Path("/elsewhere")
    step_results = Mock(return_value=[{"name": name, "outcome": outcome, "tail": []}
                                      for (name, _), outcome in zip(expected_steps, outcomes)])
    failures = Mock(side_effect=lambda team, folder, step, command: [{"step": step, "check": None, "tests": []}])
    monkeypatch.setattr(cl, "step_results", step_results)
    monkeypatch.setattr(cl, "fresh_failed_receipts", Mock(return_value=[None] * len(expected_steps)))
    monkeypatch.setattr(cl, "rerun_flaky", Mock(side_effect=lambda team, folder, steps, results: results))
    monkeypatch.setattr(cl, "g7_test_failures", failures)
    failed = [step for step, outcome in zip(expected_steps, outcomes) if outcome == "FAIL"]
    assert rerun_g7_steps(team, folder, {"g7": G7}, entries) == [{"step": step, "check": None, "tests": []}
                                                                  for step, _ in failed]
    step_results.assert_called_once_with(folder, expected_steps, {"GROUP": "integration"}, concurrent=False)
    assert failures.call_args_list == [call(team, folder, *step) for step in failed]


@pytest.mark.parametrize("ccjin_team, answer, failures, rerun, expected, asked", [
    pytest.param(True, proven(**{"cmd-pytest": ("failed", ["t/test_a.py::test_bad", "t/test_z.py::test_old"]),
                                 "cmd-lint": ("proven", [])}),
                 [PYTEST, LINT], [PYTEST], [LINT], [PYTEST], id="failed-receipt-rerun-proven-receipt-answers"),
    pytest.param(True, proven(**{"cmd-pytest": ("failed", ["t/test_q.py::test_other"]),
                                 "cmd-lint": ("failed", ["t/test_l.py::test_style"])}),
                 [PYTEST, LINT], [LINT], [PYTEST], [PYTEST, LINT], id="other-test-failed-on-base"),
    pytest.param(True, proven(**{"cmd-build": ("broken", []), "cmd-lint": ("failed", ["t/test_l.py::test_style"])}),
                 [BUILD, LINT], [LINT], [BUILD], [BUILD, LINT], id="broken-base-check-rerun-decides"),
    pytest.param(True, proven(**{"cmd-pytest": ("failed", ["t/test_a.py::test_bad"]), "cmd-lint": ("unproven", [])}),
                 [PYTEST, LINT], [PYTEST, {**LINT, "tests": ["t/test_l.py::test_style", "t/test_x.py::test_x"]}],
                 [], [PYTEST, LINT], id="unproven-rerun-fails-too"),
    pytest.param(True, proven(**{"cmd-pytest": ("failed", ["t/test_a.py::test_bad"])}),
                 [PYTEST, LINT], [PYTEST], [LINT], [PYTEST, LINT], id="missing-check-rerun-passes"),
    pytest.param(True, "error: no receipts\n", [PYTEST, LINT], [PYTEST], [LINT], [PYTEST, LINT], id="unreadable-answer"),
    pytest.param(False, None, [PYTEST, COMPILE], [{**COMPILE, "check": None}], [PYTEST], [PYTEST, COMPILE],
                 id="no-ccjin-team"),
])
def test_base_run(team, monkeypatch, ccjin_team, answer, failures, rerun, expected, asked):
    runs = []

    def run(args, **kwargs):
        runs.append((args, kwargs))
        return SimpleNamespace(stdout=answer, stderr="", returncode=1)

    monkeypatch.setattr(cl.subprocess, "run", run)
    monkeypatch.setattr(cl, "runs_ccjin", lambda team: ccjin_team)
    monkeypatch.setattr(cl, "find_tool", lambda name: ("/opt/bin/ccjin", ("PATH", "~/.local/bin")))
    cl.rerun_g7_steps.return_value = rerun
    rec = batch(member("A", "app", "P1"), g7=G7, g7_failures=failures)
    assert base_run(team, rec, FOLDER) == (expected, rerun is not None)
    assert runs == ([(["/opt/bin/ccjin", "proven", "BASE", "--json"],
                      {"cwd": FOLDER, "env": {"GROUP": "integration"}, "capture_output": True, "text": True})]
                    if ccjin_team else [])
    if rerun is None:
        cl.reset_landing.assert_not_called()
        cl.rerun_g7_steps.assert_not_called()
        return
    cl.reset_landing.assert_called_once_with(team, rec, FOLDER)
    cl.rerun_g7_steps.assert_called_once_with(team, FOLDER, rec, asked)


@pytest.mark.parametrize("single, backed, new_tree", [
    pytest.param(False, False, None, id="batch-not-backed-out"),
    pytest.param(True, False, None, id="single-not-backed-out"),
    pytest.param(False, True, "T1", id="backed-out-same-tree"),
    pytest.param(False, True, "T2", id="backed-out-tree-differs"),
    pytest.param(False, True, "nothing", id="backed-out-nothing-lands"),
])
def test_off_path_failure_case_1_publishes_with_no_new_failure(team, monkeypatch, single, backed, new_tree):
    members = [member("A", "app", "P1"), member("B", "lib", "P2")]
    rec = (members[0] | {"base": "BASE"} if single else batch(*members)) | {
        "g7_failures": [PYTEST], "g7_receipts": {"commit": "R1", "held": ["validation/jin/g9.json"]}}
    landed = batch(member("A", "app", "Q1"), member("B", "lib", "Q2"))
    cl.base_run.return_value = ([], backed)
    cl.land_batch.return_value = (None, None) if new_tree == "nothing" else (FOLDER, landed)
    cl.commit_receipts.return_value = "R2"
    git = {("rev-parse", "P2^{tree}"): "T1", ("rev-parse", "Q2^{tree}"): new_tree,
           ("diff", "--name-only", "R1^", "R1", "--", "validation/jin/"): "validation/jin/a.json\nvalidation/jin/g9.json"}
    monkeypatch.setattr(cl, "out", Mock(side_effect=lambda repo, *args: git[args]))
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=lambda args, **kwargs: SimpleNamespace(
        stdout=args[-1].encode(), returncode=0)))
    off_path_failure(team, rec, FOLDER, "land-verdict", ["lib/b.py:9 bad"], [])
    cl.base_run.assert_called_once_with(team, rec, FOLDER)
    assert cl.g7_fix_forward.call_args_list == (
        [] if new_tree == "T2" else [call(team, rec, "lib/b.py:9", "lib/b.py:9 bad")])
    published = cl.publish_landing if single else cl.publish_batch
    if not backed:
        cl.land_batch.assert_not_called()
        args = (team, "A", rec) if single else (team, rec)
        published.assert_called_once_with(*args, FOLDER, "land-verdict", no_new_failure=True)
        return
    cl.land_batch.assert_called_once_with(team, ["A", "B"], zones={"A": "app", "B": "lib"})
    if new_tree == "nothing":
        cl.wait_for_verdict.assert_not_called()
        cl.publish_batch.assert_not_called()
        return
    if new_tree == "T2":
        cl.wait_for_verdict.assert_called_once_with(team, None, landed, FOLDER, "land-verdict")
        cl.commit_receipts.assert_not_called()
        cl.publish_batch.assert_not_called()
        return
    cl.commit_receipts.assert_called_once_with(FOLDER, "G7", {
        "validation/jin/a.json": b"R1:validation/jin/a.json", "validation/jin/g9.json": b"R1:validation/jin/g9.json"})
    cl.record_positions.assert_called_once_with(team, {"refs/heads/integration": "R2"}, "receipts: G7")
    assert landed["g7_receipts"] == {"commit": "R2", "held": ["validation/jin/g9.json"]}
    cl.save_record.assert_called_with(team.dir / cl.LANDING_FILE, landed)
    cl.publish_batch.assert_called_once_with(team, landed, FOLDER, "land-verdict", no_new_failure=True)
    cl.wait_for_verdict.assert_not_called()


def test_off_path_failure_case_2_single_goes_back(team):
    rec = member("A", "app", "P1", base="BASE", g7_failures=[PYTEST])
    cl.base_run.return_value = ([PYTEST], False)
    off_path_failure(team, rec, FOLDER, "land-verdict", ["lib/b.py:9 bad"], [])
    cl.reset_landing.assert_called_once_with(team, rec, FOLDER)
    cl.drop_approval.assert_called_once_with(team, "app", "cA")
    (to, kind, text), = [c.args for c in team.notify.call_args_list]
    assert (to, kind) == ("Coord-app", "REQUEST") and "A" in text and "t/test_a.py::test_bad" in text
    assert "FIX-FORWARD" not in text
    cl.g7_fix_forward.assert_not_called()
    for name in ("publish_landing", "publish_batch", "land_batch", "wait_for_verdict"):
        getattr(cl, name).assert_not_called()


@pytest.mark.parametrize("backed", [True, False])
def test_off_path_failure_case_2_batch_sends_back_first_group_that_clears(team, backed):
    a, b, c, d = (member("A", "app", "P1"), member("B", "lib", "P2", v55_set="pair"),
                  member("C", "web", "P3", v55_set="pair"), member("D", "doc", "P4"))
    rec = batch(a, b, c, d, g7=G7, g7_failures=[PYTEST, LINT])
    without_a, without_set = batch(b, c, d), batch(a, d)
    cl.base_run.return_value = ([PYTEST], backed)
    cl.land_batch.side_effect = [(FOLDER, without_a), (FOLDER, without_set)]
    cl.rerun_g7_steps.side_effect = [[PYTEST], [LINT]]
    off_path_failure(team, rec, FOLDER, "land-verdict", ["lib/b.py:9 bad"], [])
    cl.g7_fix_forward.assert_not_called()
    assert cl.land_batch.call_args_list == [call(team, ["B", "C", "D"], zones={"B": "lib", "C": "web", "D": "doc"}),
                                            call(team, ["A", "D"], zones={"A": "app", "D": "doc"})]
    assert cl.rerun_g7_steps.call_args_list == [call(team, FOLDER, rec, [PYTEST])] * 2
    assert cl.reset_landing.call_args_list == ([] if backed else [call(team, rec, FOLDER)]) + [
        call(team, without_a, FOLDER)]
    assert cl.drop_approval.call_args_list == [call(team, "lib", "cB"), call(team, "web", "cC")]
    assert [c.args[:2] for c in team.notify.call_args_list] == [("Coord-lib", "REQUEST"), ("Coord-web", "REQUEST")]
    cl.wait_for_verdict.assert_called_once_with(team, None, without_set, FOLDER, "land-verdict")
    cl.publish_batch.assert_not_called()
    cl.hold_squash.assert_not_called()


def test_off_path_failure_case_3_holds_every_member_and_tells_orc(team):
    rec = batch(member("A", "app", "P1"), member("B", "lib", "P2"), g7=G7, g7_failures=[PYTEST])
    without_a = member("B", "lib", "Q1", base="BASE")
    cl.base_run.return_value = ([PYTEST], True)
    cl.land_batch.side_effect = [(FOLDER, without_a), (None, None)]
    cl.rerun_g7_steps.return_value = [PYTEST]
    off_path_failure(team, rec, FOLDER, "land-verdict", ["lib/b.py:9 bad"], [])
    cl.g7_fix_forward.assert_not_called()
    assert [c.args[:2] for c in cl.hold_squash.call_args_list] == [(team, "A"), (team, "B")]
    assert all("t/test_a.py::test_bad" in c.args[2] for c in cl.hold_squash.call_args_list)
    (to, kind, text), = [c.args for c in team.notify.call_args_list]
    assert (to, kind) == ("Coord-orc", "REQUEST") and "t/test_a.py::test_bad" in text
    cl.reset_landing.assert_called_once_with(team, without_a, FOLDER)
    for name in ("publish_batch", "publish_landing", "wait_for_verdict", "drop_approval"):
        getattr(cl, name).assert_not_called()


def test_fail_landing_placeless_one_route(team):
    rec = member("A", "app", "P1", base="BASE", g7_failures=[PYTEST])
    failure = "error: something broke"
    cl.base_run.return_value = ([], False)
    cl.fail_landing(team, rec, FOLDER, [failure])
    cl.base_run.assert_called_once_with(team, rec, FOLDER)
    cl.drop_approval.assert_not_called()
    team.notify.assert_not_called()
    assert cl.g7_fix_forward.call_args_list == [call(team, rec, None, failure)]
    assert cl.publish_landing.call_args_list == [call(team, "A", rec, FOLDER, "land-verdict", no_new_failure=True)]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
