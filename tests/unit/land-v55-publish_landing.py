"""Post-publication ordering, notification and failure isolation."""
import importlib
import json
import subprocess
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_publish_review", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.fixture
def unit(tmp_path, monkeypatch):
    class PublishRefused(Exception):
        pass
    class JjError(Exception):
        pass
    jj = SimpleNamespace(publish=Mock(return_value="target"), PublishRefused=PublishRefused, JjError=JjError,
                         history=Mock(return_value="jj"))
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
    monkeypatch.setattr(cl, "stamp_after_publish", Mock(), raising=False)
    monkeypatch.setattr(cl, "mark_approval_published", Mock())
    monkeypatch.setattr(cl, "squash_wos", Mock(return_value=None), raising=False)
    monkeypatch.setattr(cl, "move_live_checkout", Mock())
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, m={"base": "main"}, integration="integration", zones={"app": [], "orc": ["."]}, notify=Mock(), c=lambda key, default: default)
    rec = {"change_id": "change", "zone": "app", "commit": "S1", "position": "landed0", "base": "base0", "changed": ["file"]}
    (tmp_path / cl.LANDING_FILE).write_text("{}")
    return SimpleNamespace(team=team, rec=rec)


def test_publish_notifies_reached_zones_in_order_except_publisher(unit):
    cl.reach.return_value = ["web", "app", "orc"]
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    cl.reach.assert_called_once_with(unit.team, unit.team.dir, unit.rec["changed"], base="base0")
    assert unit.team.notify.call_args_list == [
        call("Coord-web", "NOTE", "change from zone/app is on main at target: it changes your code or code you call: file"),
        call("Orchestrator", "NOTE", "change from zone/app is on main at target: it changes your code or code you call: file"),
    ]


def test_reach_error_reports_and_publish_continues(unit, capsys):
    cl.reach.side_effect = OSError("zone-tool gone")
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert capsys.readouterr().err.splitlines() == ["publish NOTEs not sent: zone-tool gone"]
    unit.team.notify.assert_not_called()
    cl.ask_review.assert_called_once()
    cl.move_zones_onto.assert_called_once()
    assert json.loads((unit.team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"


def test_close_notes_and_review_follow_published_row_and_precede_moves(unit):
    events = []
    def close(team, change):
        assert json.loads((team.dir / cl.PUBLISHED_FILE).read_text())["change_id"] == "change"
        events.append("close")
        return ["f#1"]
    def ask(team, rec, base, target):
        assert json.loads((team.dir / cl.PUBLISHED_FILE).read_text())["commit"] == "target"
        events.append("review")
    cl.close_fixes.side_effect = close
    unit.team.notify.side_effect = lambda *args: events.append("note")
    cl.ask_review.side_effect = ask
    cl.move_zones_onto.side_effect = lambda *args, **kwargs: events.append("moves")
    cl.mark_approval_published.side_effect = lambda *args: events.append(("published", *args))
    cl.publish_landing(unit.team, "change", unit.rec, unit.team.dir, unit.team.dir)
    assert events == [("published", unit.team, "app", "S1"), "close", "note", "review", "moves"]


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


@pytest.mark.parametrize("history,runs_ccjin,outcome,g7_passed,comments_only,name,direct,no_build,no_new_failure", [
    ("ccwuji", True, None, True, False, "ccjin-proven", False, False, False),
    ("ccwuji", True, "refused", True, False, "ccjin-proven", False, False, False),
    ("ccwuji", True, "busy", True, False, "ccjin-proven", False, False, False),
    ("ccwuji", False, None, False, False, None, False, False, False),
    ("jj", False, None, False, False, None, False, False, False),
    ("ccwuji", True, None, False, False, None, False, False, False),
    ("ccwuji", False, None, True, False, "g7-passed", False, False, False),
    ("ccwuji", False, "refused", True, False, "g7-passed", False, False, False),
    ("ccwuji", False, "busy", True, False, "g7-passed", False, False, False),
    ("ccwuji", False, None, False, True, "comments-only", False, False, False),
    ("ccwuji", True, None, False, True, "comments-only", False, False, False),
    ("ccwuji", False, "refused", False, True, "comments-only", False, False, False),
    ("ccwuji", True, "refused", False, True, "comments-only", False, False, False),
    ("ccwuji", False, "refused", False, False, "g7-no-new-failure", True, False, False),
    ("ccwuji", False, "refused", False, False, "hotfix-tested", True, False, False),
    ("ccwuji", True, None, True, False, "comments-only", False, True, False),
    ("ccwuji", False, None, True, False, "comments-only", False, True, False),
    ("ccwuji", True, None, False, False, "g7-no-new-failure", False, False, True),
    ("ccwuji", False, None, True, False, "g7-no-new-failure", False, False, True),
    ("ccwuji", True, "refused", False, False, "g7-no-new-failure", False, False, True),
    ("ccwuji", True, None, False, True, "comments-only", False, False, True),
    ("ccwuji", False, None, False, False, "comments-only", False, True, True),
    ("jj", True, None, False, False, None, False, False, True),
], ids=["ccwuji", "ccwuji-refused", "ccwuji-busy", "ccwuji-no-ccjin", "jj", "ccwuji-no-g7-pass",
        "g7-passed", "g7-passed-refused", "g7-passed-busy", "comments-no-ccjin", "comments-ccjin",
        "comments-no-ccjin-refused", "comments-ccjin-refused", "g7-no-new-failure-refused", "hotfix-tested-refused",
        "retried-comments-ccjin", "retried-comments-no-ccjin", "no-new-failure", "no-new-failure-over-g7-passed",
        "no-new-failure-refused", "no-new-failure-comments", "no-new-failure-no-build", "no-new-failure-jj"])
def test_publish_landing_evidence(unit, monkeypatch, history, runs_ccjin, outcome, g7_passed, comments_only, name, direct,
                                  no_build, no_new_failure):
    team = unit.team
    team.repo = team.dir / "repo"
    cfg, folder = team.dir / "config", team.dir / "integration"
    events = Mock()
    events.publish.return_value = "target"
    if outcome:
        error = cl.codeteam_jj.JjError(f"evidence {outcome}")
        error.answer = {"verb": "evidence", "ok": False, "outcome": outcome, "exit": 3 if outcome == "refused" else 4}
        events.evidence.side_effect = error
    monkeypatch.setattr(cl, "runs_ccjin", Mock(return_value=runs_ccjin))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value=history), raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "codeteam_ccwuji", events.evidence, raising=False)
    monkeypatch.setattr(cl.codeteam_jj, "publish", events.publish)
    monkeypatch.setattr(cl, "out", Mock(return_value="RECEIPTS-TIP"))
    monkeypatch.setattr(cl, "integration_proven", Mock())
    monkeypatch.setattr(cl, "unapproved_members", Mock(return_value=[]))
    monkeypatch.setattr(cl, "approvals_lock", lambda team: nullcontext())

    if no_build:
        unit.rec["no_build"] = "comment-only: no build, no tests"
    kwargs = {"g7_passed": True} if g7_passed else {}
    if comments_only:
        kwargs["comments_only"] = True
    if no_new_failure:
        kwargs["no_new_failure"] = True
    if direct:
        with pytest.raises(SystemExit) as exc:
            cl.add_evidence(team, name, "RECEIPTS-TIP", cfg)
        assert exc.value.code == 3
        events.publish.assert_not_called()
        assert events.mock_calls == [call.evidence(["evidence", "add", name, "RECEIPTS-TIP"], team.repo, config=cfg)]
        return
    if outcome == "refused":
        with pytest.raises(SystemExit) as exc:
            cl.publish_landing(team, "change", unit.rec, folder, cfg, **kwargs)
        assert exc.value.code == 3
    elif outcome == "busy":
        with pytest.raises(cl.codeteam_jj.JjError):
            cl.publish_landing(team, "change", unit.rec, folder, cfg, **kwargs)
    else:
        cl.publish_landing(team, "change", unit.rec, folder, cfg, **kwargs)

    expected = []
    if name:
        expected.append(call.evidence(["evidence", "add", name, "RECEIPTS-TIP"], team.repo, config=cfg))
    elif history == "ccwuji":
        assert call(team.repo, "rev-parse", "refs/heads/integration") not in cl.out.call_args_list
    if outcome:
        events.publish.assert_not_called()
    else:
        expected.append(call.publish(folder, "main", "integration", "base", config=cfg))
    assert events.mock_calls == expected
    if name:
        assert call(team.repo, "rev-parse", "refs/heads/integration") in cl.out.call_args_list


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
