#!/opt/homebrew/bin/python3 -u
"""Review CLI joins real landing/findings locks, queue records and feature rounds.

Over 150 lines: separate queue/order, verdict, delayed-finding and feature-round
sequences retain distinct state transitions; actor/zone-only variants are rows.
"""
import contextlib
import io
import json
import os
import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest


def test_reviews_of_separate_entries_do_not_wait(reviewing):
    p = reviewing
    one, two = p.queue("one"), p.queue("two")
    assert [json.loads(path.read_text())["review"] for path in (one, two)] == ["pending", "pending"]
    assert [call.args[:2] for call in p.team.notify.call_args_list] == [("Kong", "REQUEST"), ("Kong", "REQUEST")]
    p.reviewed("two")
    assert json.loads(one.read_text())["review"] == "pending"
    assert json.loads(two.read_text())["review"] == "land"


def test_own_changes_and_request_commands(reviewing):
    p = reviewing
    row = {"wo": "w1", "zone": "A", "feature": "feat", "tip": "TIP", "recipient": "Kong", "seen": {"Kong": ["SEEN"]}}
    text = p.cl.stage3_request(p.team, [row])
    assert f"git -C {p.team.repo} log --no-merges -p TIP --not refs/heads/landing refs/heads/integration SEEN" in text
    assert f"codeteam-land {p.team.manifest} reviewed w1" in text
    assert "finding <feature> --wo <wo>" in text and "Stage 3" in text


def test_kong_review_records_clean_verdict_on_tip(reviewing):
    p = reviewing
    p.queue("w1")
    p.reviewed("w1")
    row = p.review("w1")
    assert (row["state"], row["reviewers"], row["seen"]) == ("land", {"Kong": "pass"}, {"Kong": ["tip-w1"]})


def test_kong_review_counts_current_guard_findings_but_not_dropped(reviewing):
    p = reviewing
    p.queue("w1")
    row = p.review("w1")
    row["requested"] = "2026-11-10T12:00:00+00:00"
    (p.team.dir / "reviews" / "w1.json").write_text(json.dumps(row))
    findings = [{"id": "feat#1", "wos": ["w1"], "by": "Kong", "also": [], "state": "open"},
                {"id": "feat#2", "wos": ["w1"], "by": "Perkins", "also": ["Kong"], "state": "closed"},
                {"id": "feat#3", "wos": ["w1"], "by": "Kong", "also": [], "state": "dropped"},
                {"id": "feat#4", "wos": ["w1"], "by": "Perkins", "also": [], "state": "open"}]
    for finding in findings:
        finding.update(time="2026-11-10T12:01:00+00:00", where="A/value:1", what="wrong result")
    with p.cl.FindingsLock(p.team):
        p.cl.save_findings(p.team, "feat", findings)
    p.reviewed("w1")
    assert p.review("w1")["reviewers"] == {"Kong": "findings"}
    assert json.loads((p.team.dir / "landed.log").read_text())["findings"] == ["feat#1", "feat#2"]


def test_kong_review_without_record_is_refused(reviewing):
    p = reviewing
    with contextlib.redirect_stderr(io.StringIO()) as err:
        with pytest.raises(SystemExit) as error:
            p.reviewed("missing")
    assert error.value.code == 5
    assert "missing" in err.getvalue() and "Stage 3" in err.getvalue()


def test_stage3_finding_waits_for_verdict_to_notify(reviewing):
    p = reviewing
    p.queue("w1")
    row = p.review("w1")
    row["feature"] = "feat"
    (p.team.dir / "reviews" / "w1.json").write_text(json.dumps(row))
    p.team.notify.reset_mock()
    with patch.dict(os.environ, CODETEAM_SESSION="Kong"):
        p.cl.cmd_finding(p.team, p.finding_args())
    assert p.cl.find_finding(p.team, "feat#1")["state"] == "open"
    p.team.notify.assert_not_called()
    p.reviewed("w1")
    assert p.team.notify.call_args.args[:2] == ("Coord-A", "REQUEST")
    assert "feat#1" in p.team.notify.call_args.args[2]


def test_feature_round_notifies_nagatha_and_she_can_finish(reviewing):
    p = reviewing
    p.cl.save_feature(p.team, {"feature": "w1", "tagged": False, "landed": [
        {"wo": "w1", "zone": "A", "hash": "hash", "time": "2026-01-01T00:00:00"}], "rounds": []})
    p.cl.features_due(p.team)
    assert [call.args[0] for call in p.team.notify.call_args_list] == ["Nagatha"]
    with patch.dict(os.environ, CODETEAM_SESSION="Nagatha"), patch.object(p.cl, "now", return_value="review-time"):
        p.cl.cmd_reviewed(p.team, SimpleNamespace(feature="w1"))
    assert p.cl.load_feature(p.team, "w1")["rounds"][0]["reviewed"] == {"Nagatha": "review-time"}


def test_kong_finding_routes_to_coordinator_and_closes_on_landing(reviewing):
    p = reviewing
    p.cl.save_feature(p.team, {"feature": "feat", "landed": [{"wo": "w1"}], "rounds": []})
    with patch.dict(os.environ, CODETEAM_SESSION="Kong"):
        p.cl.cmd_finding(p.team, p.finding_args())
    recipient, kind, text = p.team.notify.call_args.args
    assert (recipient, kind) == ("Coord-A", "REQUEST")
    assert all(token in text for token in ("FIX-FORWARD feat#1", "zone A", "work orders w1", "sev 2 spec", "A/a.py:1", "wrong"))
    assert p.cl.find_finding(p.team, "feat#1")["state"] == "open"
    p.team.cfg["review_after"] = {"enabled": False}
    p.cl.after_landing(p.team, [{"wo": "fix1", "fixes": ["feat#1"]}])
    finding = p.cl.find_finding(p.team, "feat#1")
    assert finding["state"] == "closed" and finding["fixed_by"] == "fix1"


@pytest.mark.parametrize("actor,zone,token", [("Kong", "orc", "FIX-FORWARD feat#1"),
                                             ("Perkins", "A", "Coord-A")])
def test_finding_routes_to_orchestrator(actor, zone, token, reviewing):
    p = reviewing
    p.cl.save_feature(p.team, {"feature": "feat", "landed": [{"wo": "w1"}], "rounds": []})
    with patch.dict(os.environ, CODETEAM_SESSION=actor):
        p.cl.cmd_finding(p.team, p.finding_args(zone))
    assert p.team.notify.call_args.args[:2] == ("Skippy", "REQUEST")
    assert token in p.team.notify.call_args.args[2]


def test_finding_accepts_landed_record_without_feature_review(reviewing):
    p = reviewing
    (p.team.dir / "wo" / "w1.landed.json").write_text(json.dumps({"wo": "w1", "zone": "A", "feature": "feat"}))
    with patch.dict(os.environ, CODETEAM_SESSION="Kong"):
        p.cl.cmd_finding(p.team, p.finding_args())
    assert p.cl.find_finding(p.team, "feat#1")["state"] == "open"


@pytest.mark.parametrize("actor", ["Someone", "Perkins"])
def test_nonreviewer_cannot_finish_feature_round(actor, reviewing):
    p = reviewing
    p.cl.save_feature(p.team, {"feature": "feat", "landed": [], "rounds": [{"n": 1, "reviewed": {}}]})
    with patch.dict(os.environ, CODETEAM_SESSION=actor), contextlib.redirect_stderr(io.StringIO()):
        with pytest.raises(SystemExit):
            p.cl.cmd_reviewed(p.team, SimpleNamespace(feature="feat"))
    assert p.cl.load_feature(p.team, "feat")["rounds"][0]["reviewed"] == {}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
