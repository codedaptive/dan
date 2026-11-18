"""Failure attribution, reset, and re-landing of survivors."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_fail_batch", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict("os.environ", {"SSH_AUTH_SOCK": "/tmp/test-agent.sock"}), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


class DieCalled(Exception):
    def __init__(self, message, code=cl.REFUSED):
        super().__init__(message, code)


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), zones={}, notify=Mock(), c=lambda role, default: "orc-session")
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]}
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
    return team, rec, rest


def test_bad_failure_is_rejected_without_changes(setup, monkeypatch):
    team, rec, rest = setup
    def die(message, code=cl.REFUSED):
        raise DieCalled(message, code)
    monkeypatch.setattr(cl, "die", die)
    with pytest.raises(DieCalled) as exc:
        cl.fail_batch(team, None, rec, Path("/integration"), ["not a path and line"], Path("/cfg"))
    assert exc.value.args == ("land-verdict fail: each --failure starts <path>:<line>, not: not a path and line", cl.CONFLICT)
    cl.reset_batch.assert_not_called()
    cl.land_batch.assert_not_called()
    team.notify.assert_not_called()
    cl.save_record.assert_not_called()


def test_failing_member_gets_only_its_failure_and_rest_is_published(setup, capsys):
    team, rec, rest = setup
    cl.fail_batch(team, None, rec, Path("/integration"), ["app/a.py:3 bad"], Path("/cfg"))
    team.notify.assert_called_once_with("coord-app", "REQUEST", "A failed: app/a.py:3 bad; it comes back to the zone with the same change ID to fix and squash again")
    assert "failed A: integration back on BASE; back to zone/app" in capsys.readouterr().out
    cl.land_batch.assert_called_once_with(team, ["B", "C"], Path("/cfg"))
    cl.save_record.assert_called_once_with(team.dir / cl.LANDING_FILE, {
        "base": "BASE", "batch": [{"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]})
    cl.publish_batch.assert_called_once_with(team, rest, Path("/integration"), Path("/cfg"))
    cl.wait_for_verdict.assert_not_called()


def test_one_survivor_is_published_as_single(setup):
    team, rec, rest = setup
    cl.failing_members.return_value = ({"A": ["app/a.py:3 bad"], "B": ["lib/b.py:9 bad"]}, [])
    single = {"change_id": "C", "zone": "web", "base": "BASE"}
    cl.land_batch.return_value = (Path("/integration"), single)
    cl.fail_batch(team, None, rec, Path("/integration"), ["app/a.py:3 bad", "lib/b.py:9 bad"], Path("/cfg"))
    cl.publish_landing.assert_called_once_with(team, "C", single, Path("/integration"), Path("/cfg"))
    cl.publish_batch.assert_not_called()
    cl.wait_for_verdict.assert_not_called()


def test_unmatched_failure_sends_no_duplicate_request_and_all_land(setup):
    team, rec, rest = setup
    failure = "outside/test.py:7 assertion failed"
    cl.failing_members.return_value = ({}, [failure])
    cl.land_batch.return_value = (Path("/integration"), rec)
    cl.fail_batch(team, None, rec, Path("/integration"), [failure], Path("/cfg"))
    team.notify.assert_not_called()
    cl.land_batch.assert_called_once_with(team, ["A", "B", "C"], Path("/cfg"))
    cl.save_record.assert_called_once_with(team.dir / cl.LANDING_FILE, {
        "base": "BASE", "batch": [{"change_id": "A", "zone": "app"},
                                  {"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]})
    cl.publish_batch.assert_called_once_with(team, rec, Path("/integration"), Path("/cfg"))
    cl.wait_for_verdict.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
