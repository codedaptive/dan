"""Post-publication ordering, notification and failure isolation."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_publish_review", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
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
    monkeypatch.setattr(cl, "reach", Mock(return_value=["app", "orc"]))
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "Orchestrator" if zone == "orc" else "Coord-" + zone)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "orc"])
    monkeypatch.setattr(cl, "move_zones_onto", Mock())
    monkeypatch.setattr(cl, "close_fixes", Mock(return_value=[]), raising=False)
    monkeypatch.setattr(cl, "ask_review", Mock(), raising=False)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"}, integration="integration", zones={"app": [], "orc": ["."]}, notify=Mock(), c=lambda key, default: default)
    rec = {"change_id": "change", "zone": "app", "base": "base0", "changed": ["file"]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")
    return SimpleNamespace(team=team, rec=rec)


def test_publish_queries_reach_once_with_recorded_base(unit):
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    cl.reach.assert_called_once_with(unit.team, unit.team.dir, unit.rec["changed"], base="base0")


def test_publish_notifies_reached_zones_in_order_except_publisher(unit):
    unit.team.zones = {"app": [], "orc": [], "web": [], "unused": []}
    cl.reach.return_value = ["web", "app", "orc"]
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert unit.team.notify.call_args_list == [
        call("Coord-web", "NOTE", "change from zone/app is on main at target: it changes your code or code you call: file"),
        call("Orchestrator", "NOTE", "change from zone/app is on main at target: it changes your code or code you call: file"),
    ]


def test_publish_notifies_path_dependent_report(unit):
    unit.team.zones = {"rules": ["crates/rules"], "procio": ["crates/procio"], "report": ["crates/report"]}
    unit.rec.update(zone="rules", changed=["crates/rules/src/outcome.rs"])
    cl.reach.return_value = ["report", "rules"]
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    unit.team.notify.assert_called_once_with(
        "Coord-report", "NOTE", "change from zone/rules is on main at target: it changes your code or code you call: crates/rules/src/outcome.rs")


def test_reach_error_reports_and_publish_continues(unit, capsys):
    cl.reach.side_effect = OSError("zone-tool gone")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert capsys.readouterr().err.splitlines() == ["publish NOTEs not sent: zone-tool gone"]
    unit.team.notify.assert_not_called()
    cl.ask_review.assert_called_once()
    cl.move_zones_onto.assert_called_once()
    assert json.loads((unit.team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"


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


def test_notes_follow_close_and_precede_review_and_moves(unit):
    unit.team.zones = {"app": [], "orc": []}
    events = []
    cl.close_fixes.side_effect = lambda *args: events.append("close") or []
    unit.team.notify.side_effect = lambda *args: events.append("note")
    cl.ask_review.side_effect = lambda *args: events.append("review")
    cl.move_zones_onto.side_effect = lambda *args: events.append("moves")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert events == ["close", "note", "review", "moves"]


def test_close_oserror_does_not_block_publish_or_moves(unit, capsys):
    cl.close_fixes.side_effect = OSError("disk error")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert "disk error" in capsys.readouterr().err
    assert json.loads((unit.team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"
    cl.move_zones_onto.assert_called_once()


@pytest.fixture
def retry_setup(unit, monkeypatch):
    events = []

    class Lock:
        def __enter__(self):
            events.append("lock")

        def __exit__(self, *args):
            events.append("unlock")

    lock = Mock(side_effect=lambda team: Lock())
    monkeypatch.setattr(cl, "FindingsLock", lock)
    (unit.team.dir / cl.PUBLISHED_FILE).write_text(json.dumps({"change_id": "A"}) + "\n")
    (unit.team.dir / cl.FIXES_FILE).write_text(json.dumps({"A": ["f#1"], "C": ["f#3"]}))
    return SimpleNamespace(events=events, lock=lock)


def test_retry_published_leftover_skips_unpublished_and_prints(unit, retry_setup, capsys):
    cl.close_fixes.side_effect = lambda team, change: ["f#1"] if change == "A" else []
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert cl.close_fixes.call_args_list == [call(unit.team, "change"), call(unit.team, "A")]
    assert "closed f#1 (fixed by A)" in capsys.readouterr().out


def test_published_leftovers_are_retried_in_map_order(unit, retry_setup):
    (unit.team.dir / cl.FIXES_FILE).write_text(json.dumps({"Z": ["f#9"], "A": ["f#1"], "C": ["f#3"]}))
    (unit.team.dir / cl.PUBLISHED_FILE).write_text(
        json.dumps({"change_id": "A"}) + "\n" + json.dumps({"change_id": "Z"}) + "\n")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert cl.close_fixes.call_args_list == [call(unit.team, "change"), call(unit.team, "Z"), call(unit.team, "A")]


@pytest.mark.parametrize("error", [OSError("disk failed"), KeyError("missing key")], ids=["oserror", "keyerror"])
def test_retry_error_is_reported_and_publish_continues(unit, retry_setup, capsys, error):
    def close(team, change):
        if change == "A":
            raise error
        return []

    cl.close_fixes.side_effect = close
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and "A" in lines[0] and str(error) in lines[0]
    rows = [json.loads(line) for line in (unit.team.dir / cl.PUBLISHED_FILE).read_text().splitlines()]
    assert [row["change_id"] for row in rows] == ["A", "change"]
    cl.move_zones_onto.assert_called_once()
    cl.ask_review.assert_called_once()


def test_retry_error_does_not_mask_move_failure(unit, retry_setup, capsys):
    def close(team, change):
        if change == "A":
            raise OSError("retry failed")
        return []

    cl.close_fixes.side_effect = close
    cl.move_zones_onto.side_effect = cl.codeteam_jj.JjError("move failed")
    with pytest.raises(SystemExit) as exc:
        cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert exc.value.code == 1
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 2
    assert "A" in lines[0] and "retry failed" in lines[0]
    assert "move failed" in lines[1]
    cl.ask_review.assert_called_once()


def test_move_raise_preserves_folderless_failure_and_replaces_folder_values(unit, monkeypatch):
    for zone in ("app", "orc"):
        (unit.team.root / "zwt" / zone).mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "orc", "gone"])
    moves = unit.team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps({"gone": "failed: boom", "app": "failed: old"}))
    cl.move_zones_onto.side_effect = cl.codeteam_jj.JjError("move failed")

    with pytest.raises(SystemExit):
        cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)

    assert json.loads(moves.read_text()) == {
        "gone": "failed: boom", "app": "failed-after-publish", "orc": "failed-after-publish"
    }


def test_move_raise_drops_folderless_nonfailure(unit, monkeypatch):
    (unit.team.root / "zwt" / "app").mkdir(parents=True)
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["app", "gone"])
    moves = unit.team.dir / cl.MOVES_FILE
    moves.write_text(json.dumps({"gone": "later"}))
    cl.move_zones_onto.side_effect = cl.codeteam_jj.JjError("move failed")

    with pytest.raises(SystemExit):
        cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)

    assert json.loads(moves.read_text()) == {"app": "failed-after-publish"}


def test_retry_releases_findings_lock_before_closing(unit, retry_setup):
    def close(team, change):
        retry_setup.events.append(f"close:{change}")
        return []

    cl.close_fixes.side_effect = close
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert retry_setup.events == ["close:change", "lock", "unlock", "close:A"]
    retry_setup.lock.assert_called_once_with(unit.team)


def test_no_fixes_map_does_not_construct_findings_lock(unit, monkeypatch):
    lock = Mock()
    monkeypatch.setattr(cl, "FindingsLock", lock)
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    lock.assert_not_called()
    cl.close_fixes.assert_called_once_with(unit.team, "change")


def test_publishing_change_is_not_closed_twice(unit, retry_setup):
    (unit.team.dir / cl.FIXES_FILE).write_text(json.dumps({"change": ["f#2"]}))
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    cl.close_fixes.assert_called_once_with(unit.team, "change")


@pytest.mark.parametrize("name, text", [
    (cl.PUBLISHED_FILE, "5\n"),
    (cl.FIXES_FILE, "null"),
    (cl.FIXES_FILE, "[1]"),
], ids=["log-row-not-object", "map-null", "map-list"])
def test_malformed_map_or_log_is_one_line_and_publish_continues(unit, retry_setup, capsys, name, text):
    (unit.team.dir / name).write_text(text)
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 1 and lines[0].startswith("published changes' findings not retried:")
    cl.close_fixes.assert_called_once_with(unit.team, "change")
    cl.move_zones_onto.assert_called_once()
    cl.ask_review.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
