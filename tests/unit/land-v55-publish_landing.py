"""Post-publication ordering, notification and failure isolation."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_publish_review", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class PublishRefused(Exception):
        pass
    class JjError(Exception):
        pass
    jj = SimpleNamespace(publish=Mock(return_value="target"), PublishRefused=PublishRefused, JjError=JjError)
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "base"}))
    monkeypatch.setattr(cl, "record_positions", Mock())
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(cl, "touches_zone", lambda zones, changed, zone: True)
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "orc"])
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "close_fixes", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "ask_review", Mock(), raising=False)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"}, integration="integration", zones={"app": [], "orc": []}, notify=Mock())
    rec = {"change_id": "change", "zone": "app", "changed": ["file"]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")
    return SimpleNamespace(team=team, rec=rec)


def test_orc_note_goes_to_orchestrator(unit):
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert unit.team.notify.call_args.args[0:2] == ("Orchestrator", "NOTE")


def test_close_and_review_follow_published_row_and_precede_moves(unit):
    events = []
    def close(team, change):
        assert json.loads((team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"
        events.append("close")
        return ["f#1"]
    def ask(team, rec, base, target):
        assert json.loads((team.dir / cl.PUBLISHED_FILE).read_text())["commit"] == "target"
        events.append("review")
    cl.close_fixes.side_effect = close
    cl.ask_review.side_effect = ask
    cl.move_zones_onto.side_effect = lambda *args: events.append("moves")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert events == ["close", "review", "moves"]


def test_close_oserror_does_not_block_publish_or_moves(unit, capsys):
    cl.close_fixes.side_effect = OSError("disk error")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert "disk error" in capsys.readouterr().err
    assert json.loads((unit.team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"
    cl.move_zones_onto.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
