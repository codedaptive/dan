"""Published changes' pending fixes are retried by later publishes."""
import importlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP") != "integration",
    reason="zone integration test",
)

cl = setup.load_entry("cl_close_leftover", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def publishing(tmp_path, monkeypatch):
    class PublishRefused(Exception):
        pass

    class JjError(Exception):
        pass

    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        publish=Mock(return_value="target"), PublishRefused=PublishRefused, JjError=JjError))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "base"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(cl, "touches_zone", lambda zones, changed, zone: False)
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app"])
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    monkeypatch.setattr(cl, "ask_review", Mock())
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"},
                           integration="integration", zones={"app": []}, notify=Mock(), c=lambda key, default: default)
    (tmp_path / "findings").mkdir()
    cl.save_findings(team, "f", [{"id": "f#1", "state": "open"}, {"id": "f#3", "state": "open"}])
    (tmp_path / cl.FIXES_FILE).write_text(json.dumps({"A": ["f#1"], "C": ["f#3"]}))
    (tmp_path / cl.PUBLISHED_FILE).write_text(json.dumps({"change_id": "A"}) + "\n")
    return team


def test_publish_retries_published_fixes_and_preserves_unpublished(publishing, capsys):
    team = publishing
    (team.dir / cl.LANDING_FILE).write_text("{}")
    rec = {"change_id": "B", "zone": "app", "commit": "SB", "position": "landed0", "base": "base0", "changed": ["file"]}
    cl.publish_landing(team, "B", rec, team.dir, team.dir)
    assert cl.find_finding(team, "f#1")["state"] == "closed"
    assert cl.find_finding(team, "f#1")["fixed_by"] == "A"
    assert cl.find_finding(team, "f#3")["state"] == "open"
    assert json.loads((team.dir / cl.FIXES_FILE).read_text()) == {"C": ["f#3"]}
    assert "closed f#1 (fixed by A)" in capsys.readouterr().out


def test_failed_leftover_is_retried_on_next_publish(publishing, monkeypatch, capsys):
    team = publishing
    real_update = cl.update_finding
    failed = []

    def update(team, fid, **fields):
        if fid == "f#1" and not failed:
            failed.append(fid)
            raise OSError("update failed")
        return real_update(team, fid, **fields)

    monkeypatch.setattr(cl, "update_finding", update)
    (team.dir / cl.LANDING_FILE).write_text("{}")
    cl.publish_landing(team, "B", {"change_id": "B", "zone": "app", "commit": "SB", "position": "landed0", "base": "base0",
                                   "changed": ["file"]}, team.dir, team.dir)
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and "A" in lines[0] and "update failed" in lines[0]
    assert json.loads((team.dir / cl.FIXES_FILE).read_text()) == {"A": ["f#1"], "C": ["f#3"]}
    assert cl.find_finding(team, "f#1")["state"] == "open"
    assert cl.move_zones_onto.call_count == 1
    assert cl.ask_review.call_count == 1
    (team.dir / cl.LANDING_FILE).write_text("{}")
    cl.publish_landing(team, "D", {"change_id": "D", "zone": "app", "commit": "SD", "position": "landed1", "base": "base0",
                                   "changed": ["file"]}, team.dir, team.dir)
    assert cl.find_finding(team, "f#1")["state"] == "closed"
    assert cl.find_finding(team, "f#1")["fixed_by"] == "A"
    assert cl.find_finding(team, "f#3")["state"] == "open"
    assert json.loads((team.dir / cl.FIXES_FILE).read_text()) == {"C": ["f#3"]}
    assert "closed f#1 (fixed by A)" in capsys.readouterr().out


@pytest.mark.parametrize("failure", [pytest.param(RuntimeError("close failed"), id="runtime-error")])
def test_close_published_fixes_continues_after_own_failure(publishing, monkeypatch, capsys, failure):
    team = publishing
    real_close = cl.close_fixes

    def close(team, change_id):
        if change_id == "B":
            raise failure
        return real_close(team, change_id)

    monkeypatch.setattr(cl, "close_fixes", close)
    error = None
    try:
        cl.close_published_fixes(team, "B")
    except Exception as exc:
        error = exc
    assert error is None, f"own close propagated: {error}"
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and "B" in lines[0] and "close failed" in lines[0]
    assert cl.find_finding(team, "f#1")["state"] == "closed"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
