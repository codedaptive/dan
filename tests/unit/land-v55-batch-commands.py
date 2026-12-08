"""Batch dispatch, verdicts and conflict continuation."""
import importlib
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_batch_commands", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


class DieCalled(Exception):
    def __init__(self, message, code=cl.REFUSED):
        super().__init__(message, code)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=Path("/repo"), integration="integration", m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "Lock", lambda team: nullcontext())
    monkeypatch.setattr(cl, "jj_failures", lambda step: nullcontext())
    monkeypatch.setattr(cl, "jj_config", lambda team: Path("/cfg"))
    monkeypatch.setattr(cl, "positions_hold", lambda team: False)
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "batch_queue", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "fail_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "fail_landing", Mock())
    monkeypatch.setattr(cl, "g7_slow_tests", Mock())
    monkeypatch.setattr(cl, "integration_folder", lambda team, cfg: Path("/integration"))
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(resolve_revision=Mock(side_effect=lambda repo, change, config: (change, "COMMIT"))))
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
    cl.batch_queue.assert_not_called()


@pytest.mark.parametrize("change,verdict,recheck,failed,exit_code", [
    pytest.param(None, "pass", False, None, 0, id="batch-pass"),
    pytest.param("B", "pass", False, None, 0, id="named-batch-pass"),
    pytest.param("A", "fail", False, None, 0, id="batch-fail"),
    pytest.param(None, "pass", True, None, 5, id="recheck-not-run"),
    pytest.param(None, "pass", True, ["compile app"], 5, id="recheck-failed"),
    pytest.param(None, "pass", True, [], 0, id="recheck-passed"),
])
def test_batch_verdict_dispatch_passes_whole_batch_to_slow_flag(setup, change, verdict, recheck, failed, exit_code):
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}]}
    if recheck:
        rec["g7_check_again"] = True
    if failed is not None:
        rec["g7_failed"] = failed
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
        cl.publish_batch.assert_called_once_with(setup, rec, Path("/integration"), Path("/cfg"), g7_passed=True)
        cl.fail_batch.assert_not_called()
    else:
        cl.fail_batch.assert_called_once_with(setup, rec, Path("/integration"), failures, Path("/cfg"))
        cl.publish_batch.assert_not_called()


@pytest.mark.parametrize("verdict", ["pass", "fail"])
def test_single_verdict_keeps_single_dispatch(setup, verdict):
    rec = {"change_id": "A", "zone": "app"}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    failures = ["app/a.py:3 bad"] if verdict == "fail" else []
    cl.cmd_land_verdict(setup, SimpleNamespace(change="A", verdict=verdict, failure=failures))
    if verdict == "pass":
        cl.publish_landing.assert_called_once_with(setup, "A", rec, Path("/integration"), Path("/cfg"), g7_passed=True)
    else:
        cl.fail_landing.assert_called_once_with(setup, rec, Path("/integration"), failures, Path("/cfg"))


@pytest.mark.parametrize("change, resolved, waits", [
    pytest.param("B", "OTHER", True, id="change-id"),
    pytest.param("cb12", "CB", True, id="resolves-to-landed-commit"),
    pytest.param("cb12", "REWORKED", False, id="resolves-to-another-commit"),
])
def test_verdict_names_a_waiting_change_by_id_or_landed_commit(setup, monkeypatch, change, resolved, waits):
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    cl.codeteam_jj.resolve_revision.side_effect = lambda repo, revision, config: ("someid", resolved)
    rec = {"base": "BASE", "batch": [{"change_id": "A", "commit": "CA", "zone": "app"}, {"change_id": "B", "commit": "CB", "zone": "lib"}]}
    (setup.dir / cl.LANDING_FILE).write_text(json.dumps(rec))
    if waits:
        cl.cmd_land_verdict(setup, SimpleNamespace(change=change, verdict="pass", failure=[]))
        cl.publish_batch.assert_called_once_with(setup, rec, Path("/integration"), Path("/cfg"), g7_passed=True)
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


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
