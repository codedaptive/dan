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


@pytest.fixture
def setup(monkeypatch):
    team = SimpleNamespace(dir=Path("/team"), notify=Mock())
    rec = {"base": "BASE", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]}
    rest = {"base": "BASE", "batch": [{"change_id": "B", "zone": "lib"}, {"change_id": "C", "zone": "web"}]}
    monkeypatch.setattr(cl, "landing_members", lambda rec: rec.get("batch", [rec]), raising=False)
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "coord-" + zone)
    monkeypatch.setattr(cl, "failing_members", Mock(return_value={"A": ["app/a.py:3 bad"]}), raising=False)
    monkeypatch.setattr(cl, "reset_batch", Mock(return_value="BASE"), raising=False)
    monkeypatch.setattr(cl, "land_batch", Mock(return_value=(Path("/integration"), rest)), raising=False)
    monkeypatch.setattr(cl, "g7_masked", Mock(return_value=False), raising=False)
    monkeypatch.setattr(cl, "wait_for_verdict", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_batch", Mock(), raising=False)
    monkeypatch.setattr(cl, "publish_landing", Mock())
    monkeypatch.setattr(cl, "save_record", Mock())
    return team, rec, rest


def test_bad_failure_is_rejected_without_changes(setup, capsys):
    team, rec, rest = setup
    with pytest.raises(SystemExit) as exc:
        cl.fail_batch(team, None, rec, Path("/integration"), ["not a path and line"], Path("/cfg"))
    assert exc.value.code == 2
    assert "not a path and line" in capsys.readouterr().err
    cl.reset_batch.assert_not_called()
    cl.land_batch.assert_not_called()
    team.notify.assert_not_called()
    cl.save_record.assert_not_called()


@pytest.mark.parametrize("masked", [True, False])
def test_failing_member_gets_only_its_failure_and_rest_is_relanded(setup, masked, capsys):
    team, rec, rest = setup
    failures = ["app/a.py:3 bad"]
    cl.g7_masked.return_value = masked
    cl.fail_batch(team, None, rec, Path("/integration"), failures, Path("/cfg"))
    cl.reset_batch.assert_called_once()
    team.notify.assert_called_once_with("coord-app", "REQUEST", "A failed: app/a.py:3 bad; it comes back to the zone with the same change ID to fix and squash again")
    assert "failed A: integration back on BASE; back to zone/app" in capsys.readouterr().out
    cl.land_batch.assert_called_once_with(team, ["B", "C"], Path("/cfg"))
    if masked:
        cl.wait_for_verdict.assert_called_once()
        cl.publish_batch.assert_not_called()
    else:
        cl.save_record.assert_called_once()
        cl.publish_batch.assert_called_once()
        cl.wait_for_verdict.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
