"""Batch dispatch, verdicts and conflict continuation."""
import importlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

no_seat = importlib.import_module("land-v55-setup").no_seat
pytestmark = pytest.mark.usefixtures("no_seat")

cl = importlib.import_module("land-v55-setup").load_entry("cl_batch_commands", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
batch_queue = cl.batch_queue


class DieCalled(Exception):
    def __init__(self, message, code=cl.REFUSED):
        super().__init__(message, code)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=Path("/repo"), integration="integration", m={"base": "main"}, c=lambda k, d: d, notify=Mock())
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "Lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "jj_failures", lambda step: nullcontext())
    monkeypatch.setattr(cl, "positions_hold", lambda team: False)
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "batch_queue", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "fail_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "fail_landing", Mock())
    monkeypatch.setattr(cl, "g7_slow_tests", Mock())
    monkeypatch.setattr(cl, "integration_folder", lambda team: Path("/integration"))
    monkeypatch.setattr(cl, "wuji_published", Mock(return_value=None))
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(resolve_revision=Mock(side_effect=lambda repo, change: (change, "COMMIT"))))
    return team


@pytest.mark.parametrize("all_flag", [False, True])
def test_empty_batch_reports_nothing_waiting(setup, capsys, all_flag):
    cl.cmd_land_change(setup, SimpleNamespace(change=None, all=all_flag))
    assert "nothing to land: no approved squash waits" in capsys.readouterr().out
    cl.land_batch.assert_not_called()


def test_change_and_all_are_conflicting_arguments(setup, monkeypatch):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    with pytest.raises(DieCalled) as exc:
        cl.cmd_land_change(setup, SimpleNamespace(change="A", all=True))
    assert exc.value.args == ("land-change: name a change or --all, not both", cl.CONFLICT)


def test_waiting_batch_refuses_and_lists_all_ids(setup, monkeypatch):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps({"batch": [{"change_id": "A"}, {"change_id": "B"}]}))
    with pytest.raises(DieCalled) as exc:
        cl.cmd_land_change(setup, SimpleNamespace(change=None, all=True))
    assert exc.value.args == (
        "land-change: A B are landed and wait for one verdict: land-verdict pass|fail", cl.REFUSED)
    cl.batch_queue.assert_called_once_with(setup)


@pytest.mark.parametrize("change,verdict,recheck,failed,extra,exit_code", [
    pytest.param(None, "pass", False, None, {}, 0, id="batch-pass"),
    pytest.param("B", "pass", False, None, {}, 0, id="named-batch-pass"),
    pytest.param("A", "fail", False, None, {}, 0, id="batch-fail"),
    pytest.param(None, "pass", True, None, {}, 5, id="recheck-not-run"),
    pytest.param(None, "pass", True, ["compile app"], {}, 5, id="recheck-failed"),
    pytest.param(None, "pass", True, [], {}, 0, id="recheck-passed"),
    pytest.param(None, "pass", False, None,
                 {"added": "2026-01-01T10:00:00+00:00", "g7": [{"step": "s", "command": "c"}]},
                 5, id="added-g7-not-run"),
    pytest.param(None, "pass", False, None,
                 {"added": "2026-01-01T10:00:00+00:00", "g7": [{"step": "s", "command": "c"}],
                  "g7_started": "2026-01-01T09:00:00+00:00", "g7_failed": []},
                 5, id="added-g7-before-add"),
    pytest.param(None, "pass", False, None,
                 {"added": "2026-01-01T10:00:00+00:00", "g7": [{"step": "s", "command": "c"}],
                  "g7_started": "2026-01-01T10:05:00+00:00", "g7_failed": []},
                 0, id="added-g7-ran-after"),
    pytest.param(None, "pass", False, None,
                 {"added": "2026-01-01T10:00:00+00:00", "g7": []},
                 0, id="added-no-g7-steps"),
])
def test_batch_verdict_dispatch_passes_whole_batch_to_slow_flag(setup, change, verdict, recheck, failed, extra, exit_code):
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]}
    rec.update(extra)
    if recheck:
        rec["g7_check_again"] = True
    if failed is not None:
        rec["g7_failed"] = failed
    if verdict == "fail":
        rec["g7_failures"] = [{"step": "s", "check": None, "tests": []}]
    path = setup.dir / cl.LANDING_FILE
    path.write_text(json.dumps(rec))
    failures = ["app/a.py:3 bad"] if verdict == "fail" else []
    try:
        cl.cmd_land_verdict(setup, SimpleNamespace(change=change, verdict=verdict, failure=failures))
        result = 0
    except SystemExit as exc:
        result = exc.code
    assert result == exit_code
    if exit_code:
        assert json.loads(path.read_text()) == rec
        cl.publish_batch.assert_not_called()
        cl.publish_landing.assert_not_called()
        return
    cl.g7_slow_tests.assert_called_once_with(setup, Path("/integration"), rec)
    if verdict == "pass":
        cl.publish_batch.assert_called_once_with(setup, rec, Path("/integration"), g7_passed=True)
        cl.fail_batch.assert_not_called()
    else:
        cl.fail_batch.assert_called_once_with(setup, rec, Path("/integration"), failures)
        cl.publish_batch.assert_not_called()


@pytest.mark.parametrize("verdict", ["pass", "fail"])
def test_single_verdict_keeps_single_dispatch(setup, verdict):
    rec = {"change_id": "A", "zone": "app",
           **({"g7_failures": [{"step": "s", "check": None, "tests": []}]} if verdict == "fail" else {})}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    failures = ["app/a.py:3 bad"] if verdict == "fail" else []
    cl.cmd_land_verdict(setup, SimpleNamespace(change="A", verdict=verdict, failure=failures))
    if verdict == "pass":
        cl.publish_landing.assert_called_once_with(setup, "A", rec, Path("/integration"), g7_passed=True)
    else:
        cl.fail_landing.assert_called_once_with(setup, rec, Path("/integration"), failures)


@pytest.mark.parametrize("batched", [
    pytest.param(True, id="ccwuji-batch"),
    pytest.param(False, id="ccwuji-single"),
])
def test_fail_on_ccjin_record_commits_g7_receipts_under_ccwuji(setup, monkeypatch, batched):
    # G7's receipts ride in the publish an off-path fail may make (SPEC v5.5 §11); a traced fail backs them out with
    # the batch.
    monkeypatch.setattr(cl, "commit_g7_receipts", Mock())
    rec = {"base": "BASE", "g7_no_checks": [], "g7_failures": [{"step": "s", "check": None, "tests": []}],
           **({"batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]} if batched
              else {"change_id": "A", "zone": "app"})}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    cl.cmd_land_verdict(setup, SimpleNamespace(change=None, verdict="fail", failure=["lib/b.py:9 bad"]))
    folder = Path("/integration")
    cl.commit_g7_receipts.assert_called_once_with(setup, rec, folder)
    failed = cl.fail_batch if batched else cl.fail_landing
    failed.assert_called_once_with(setup, rec, folder, ["lib/b.py:9 bad"])


@pytest.mark.parametrize("batched, failures", [
    pytest.param(True, {}, id="batch-no-key"),
    pytest.param(True, {"g7_failures": []}, id="batch-empty"),
    pytest.param(False, {}, id="single-no-key"),
    pytest.param(False, {"g7_failures": []}, id="single-empty"),
])
def test_fail_naming_no_failure_is_refused_before_anything_moves_under_ccwuji(setup, monkeypatch, batched, failures):
    # SPEC v5.5 §11 "A fail that names no failure": refused, exit 2, before any base run or back-out; nothing moves.
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    monkeypatch.setattr(cl, "commit_g7_receipts", Mock())
    rec = {"base": "BASE", "g7_no_checks": [], **failures,
           **({"batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]} if batched
              else {"change_id": "A", "zone": "app"})}
    path = setup.dir / cl.LANDING_FILE
    written = json.dumps(rec)
    path.write_text(written)
    with pytest.raises(DieCalled) as exc:
        cl.cmd_land_verdict(setup, SimpleNamespace(change=None, verdict="fail", failure=["lib/b.py:9 bad"]))
    assert exc.value.args[1] == cl.CONFLICT == 2
    assert "g7-run" in exc.value.args[0]
    for name in ("commit_g7_receipts", "g7_slow_tests", "fail_batch", "fail_landing"):
        getattr(cl, name).assert_not_called()
    assert path.read_text() == written


@pytest.mark.parametrize("change, resolved, waits", [
    pytest.param("B", "OTHER", True, id="change-id"),
    pytest.param("cb12", "CB", True, id="resolves-to-landed-commit"),
    pytest.param("cb12", "REWORKED", False, id="resolves-to-another-commit"),
])
def test_verdict_names_a_waiting_change_by_id_or_landed_commit(setup, monkeypatch, change, resolved, waits):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    cl.codeteam_jj.resolve_revision.side_effect = lambda repo, revision: ("someid", resolved)
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "CA", "zone": "app"}, {"change_id": "B", "commit": "CB", "zone": "lib"}]}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    if waits:
        cl.cmd_land_verdict(setup, SimpleNamespace(change=change, verdict="pass", failure=[]))
        cl.publish_batch.assert_called_once_with(setup, rec, Path("/integration"), g7_passed=True)
    else:
        with pytest.raises(DieCalled) as exc:
            cl.cmd_land_verdict(setup, SimpleNamespace(change=change, verdict="pass", failure=[]))
        assert exc.value.args == (f"land-verdict {change}: {change} is not a change waiting (A, B)", cl.REFUSED)
        cl.publish_batch.assert_not_called()


def test_conflict_go_on_notifies_and_returns(setup, monkeypatch, capsys):
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-app")
    landing = SimpleNamespace(conflicts=["a.py"], resolved=["CHANGELOG.md"])
    assert cl.refuse_conflicted_landing(setup, "A", "app", landing, go_on=True) is None
    setup.notify.assert_called_once_with("coord-app", "REQUEST", "A conflicted on integration: a.py; the squash comes back with the same change ID to resolve and squash again")
    assert capsys.readouterr().out == "conflicted A: back to zone/app\nunion-resolved: CHANGELOG.md\n  a.py\n"


@pytest.mark.parametrize("case, code", [("ready", 0), ("unapproved", 5), ("held", 5), ("replaced", 5)])
def test_cmd_land_change_named_set(setup, monkeypatch, capsys, case, code):
    team = setup
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"pair": {
        "members": [{"zone": "lib", "wo": "wb"}, {"zone": "app", "wo": "wa"}],
        "named": "2025-12-01T00:00:00+00:00", "squashed": {}, "g4": {}}}))
    monkeypatch.setattr(cl, "zone_at_commit", lambda team, commit, what: "lib")
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "lib"])
    monkeypatch.setattr(cl, "zone_squash", lambda team, zone: {"app": "A", "lib": "NEW" if case == "replaced" else "B"}[zone])
    monkeypatch.setattr(cl, "zone_squash_commit", lambda team, zone: {"app": "CA", "lib": "CB"}[zone])
    monkeypatch.setattr(cl, "standing_approval", lambda team, zone, commit: None if case == "unapproved" and zone == "app" else {"approved": "2026-01-01T00:00:00+00:00"})
    monkeypatch.setattr(cl, "squash_holds", lambda team: {"A": {"zone": "app", "because": "pause"}} if case == "held" else {})
    monkeypatch.setattr(cl, "wait_for_verdict", Mock())
    monkeypatch.setattr(cl, "batch_queue", batch_queue)
    cl.land_batch.return_value = (Path("/integration"), {"batch": [{"change_id": "B"}, {"change_id": "A"}]})
    try:
        cl.cmd_land_change(team, SimpleNamespace(change="B", all=False))
        actual = 0
    except SystemExit as exc:
        actual = exc.code
    assert actual == code
    if code:
        output = capsys.readouterr()
        assert ("B" if case == "replaced" else "A") in output.err + output.out
        cl.land_batch.assert_not_called()
    else:
        assert cl.land_batch.call_args.args[1] == ["B", "A"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
