#!/opt/homebrew/bin/python3 -u
"""Recheck records join findings/landing locks and real worker threads.

Over 150 lines: append/retry/finding closure, checkout and held-lock sequences
are distinct proofs. Runner/environment cases are in land-v52-recheck-runner.py.
"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


def test_recheck_file_preserves_appends_and_unreadable(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    path = team.dir / "recheck.jsonl"
    path.write_text('{"M":"one"}\nnot json\n{"M":"two"}\n')
    rows = rechecking.cl.read_recheck(team)
    assert rows == [{"M": "one"}, {"bad": "not json", "done": "unreadable"}, {"M": "two"}]
    assert rechecking.cl.pending_recheck(rows) == 0
    with path.open("a") as f:
        f.write('{"M":"three"}\n')
    rechecking.cl.mark_recheck_done(team, 0, "now")
    assert rechecking.cl.read_recheck(team) == [
        {"M": "one", "done": "now"},
        {"bad": "not json", "done": "unreadable"},
        {"M": "two"},
        {"M": "three"},
    ]
    assert rechecking.cl.pending_recheck(rechecking.cl.read_recheck(team)) == 2


def test_itest_checkout_missing(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    with patch.object(rechecking.cl, "git", return_value=SimpleNamespace(returncode=0)) as git:
        assert rechecking.cl.itest_checkout(team, "merge1") == team.dir / "itest"
    git.assert_called_once_with(
        team.repo, "worktree", "add", "--detach", str(team.dir / "itest"), "merge1", check=False
    )


def test_step_results_outcome_tail_and_per_step_time(rechecking, tmp_path):
    results = rechecking.pool_case()
    assert [r["outcome"] for r in results] == ["FAIL", "PASS"]
    assert [r["name"] for r in results] == ["first", "second"]
    assert [r["seconds"] for r in results] == [5, 5]
    assert results[0]["tail"] == [f"line {i}" for i in range(5, 35)]
    assert results[1]["tail"] == ["ok"]


def test_recheck_one_open_add_close(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    rec = {"wo": "work", "zone": "A", "feature": "feature", "fixes": ["prior#1"]}
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps(rec))
    rows = [
        {"time": "then", "M": m, "wo": "work", "overlapping": ["other"], "zones": ["A"]}
        for m in ("merge11111111", "merge22222222", "merge33333333")
    ]
    path = team.dir / "recheck.jsonl"
    path.write_text("".join((json.dumps(r) + "\n" for r in rows)))
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest", create=True),
        patch.object(
            rechecking.cl, "recheck_steps", return_value=([("type check", "check")], [("tests A", "test")]), create=True
        ),
        patch.object(
            rechecking.cl,
            "step_results",
            side_effect=rechecking.stamped(
                [
                    [{"name": "type check", "outcome": "PASS", "seconds": 1, "tail": []}],
                    [{"name": "tests A", "outcome": "FAIL", "seconds": 2, "tail": []}],
                    [{"name": "type check", "outcome": "PASS", "seconds": 1, "tail": []}],
                    [{"name": "tests A", "outcome": "FAIL", "seconds": 2, "tail": []}],
                    [{"name": "type check", "outcome": "PASS", "seconds": 1, "tail": []}],
                    [{"name": "tests A", "outcome": "PASS", "seconds": 2, "tail": []}],
                ]
            ),
            create=True,
        ),
        patch.object(rechecking.cl, "after_landing") as after,
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        rechecking.cl.recheck_one(team, [rows[0]])
        results = [json.loads(x) for x in (team.dir / "integration-results.jsonl").read_text().splitlines()]
        assert len(results) == 1 and results[0]["tests"][-1]["result"] == "fail"
        [finding] = rechecking.cl.load_findings(team, "feature")
        assert (finding["id"], finding["test"], finding["Ms"], finding["kind"], finding["zone"]) == (
            "feature#1",
            "tests A",
            ["merge11111111"],
            "test",
            "A",
        )
        assert rechecking.cl.find_finding(team, "feature#1")["state"] == "open"
        assert team.notify.call_count == 1
        to, kind, message = team.notify.call_args.args
        assert (to, kind) == ("Coord-A", "REQUEST") and "feature#1" in message and ("--fixes feature#1" in message)
        assert rechecking.cl.read_recheck(team)[0]["done"] == "now"
        assert after.call_count == 1 and "fixes" not in after.call_args.args[1][0]
        rechecking.cl.recheck_one(team, [rows[1]])
        [finding] = rechecking.cl.load_findings(team, "feature")
        assert finding["Ms"] == ["merge11111111", "merge22222222"] and team.notify.call_count == 1
        rechecking.cl.recheck_one(team, [rows[2]])
        assert rechecking.cl.find_finding(team, "feature#1")["state"] == "closed"
        rechecking.cl.update_finding(team, "feature#1", reason="verified")
        assert rechecking.cl.find_finding(team, "feature#1")["reason"] == "verified"


def test_recheck_close_records_full_closing_commit(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    finding = {"id": "feat#1", "state": "open", "by": "recheck", "test": "a", "Ms": ["11111111111111111111"]}
    (team.dir / "findings").mkdir(exist_ok=True)
    rechecking.cl.save_findings(team, "feat", [finding])
    row = {"time": "then", "M": "abcdef0123456789abcd", "wo": "work", "overlapping": [], "zones": ["A"]}
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps({"wo": "work", "zone": "A", "feature": "feat"}))
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest"),
        patch.object(rechecking.cl, "recheck_steps", return_value=([], [("a", "test")])),
        patch.object(
            rechecking.cl,
            "step_results",
            side_effect=rechecking.stamped([[], [{"name": "a", "outcome": "PASS", "seconds": 1, "tail": []}]]),
        ),
        patch.object(rechecking.cl, "after_landing"),
        patch.object(rechecking.cl, "now", return_value="t2"),
    ):
        rechecking.cl.recheck_one(team, [row])
    finding = rechecking.cl.find_finding(team, "feat#1")
    assert finding.get("closed_at") == "abcdef0123456789abcd"
    assert (finding["state"], finding["closed"], finding["fixed_by"]) == ("closed", "t2", None)
    assert "abcdef0123" in finding["reason"]


def test_recheck_one_compile_failure_skips_tests(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    row = {"time": "then", "M": "merge", "wo": "work", "overlapping": [], "zones": ["A"]}
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps({"wo": "work", "zone": "A"}))
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest", create=True),
        patch.object(
            rechecking.cl, "recheck_steps", return_value=([("type check", "check")], [("tests A", "test")]), create=True
        ),
        patch.object(
            rechecking.cl,
            "step_results",
            side_effect=rechecking.stamped([[{"name": "type check", "outcome": "FAIL", "seconds": 1, "tail": []}]]),
            create=True,
        ) as steps,
        patch.object(rechecking.cl, "after_landing"),
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        result = rechecking.cl.recheck_one(team, [row])
    assert steps.call_count == 1
    assert result["tests"] == [{"name": "type check", "result": "fail", "seconds": 1.0, "group": "compile"}]


def test_recheck_one_orc_notifies_orchestrator(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    row = {"time": "then", "M": "merge", "wo": "work", "overlapping": [], "zones": ["orc"]}
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps({"wo": "work", "zone": "orc"}))
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest", create=True),
        patch.object(rechecking.cl, "recheck_steps", return_value=([], [("tests orc", "test")]), create=True),
        patch.object(
            rechecking.cl,
            "step_results",
            side_effect=rechecking.stamped([[], [{"name": "tests orc", "outcome": "FAIL", "seconds": 1, "tail": []}]]),
            create=True,
        ),
        patch.object(rechecking.cl, "after_landing"),
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        rechecking.cl.recheck_one(team, [row])
    assert team.notify.call_args.args[0:2] == ("Skippy", "REQUEST")


def test_recheck_checkout_failure_records_notifies_once_and_stays_pending(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    row = {
        "time": "then",
        "M": "0123456789abcdef",
        "wo": "work-a",
        "set": ["work-a", "work-b"],
        "overlapping": ["prior"],
        "zones": ["A"],
    }
    recs = [{"wo": "work-a", "zone": "A"}, {"wo": "work-b", "zone": "B"}]
    for rec in recs:
        (team.dir / "wo" / f"{rec['wo']}.landed.json").write_text(json.dumps(rec))
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")

    with (
        patch.object(rechecking.cl, "git", side_effect=rechecking.failed_git),
        patch.object(rechecking.cl, "step_results") as steps,
        patch.object(rechecking.cl, "apply_recheck_findings") as findings,
        patch.object(rechecking.cl, "after_landing") as after,
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        result = rechecking.cl.recheck_one(team, [row])
        again = rechecking.cl.recheck_one(team, [rechecking.cl.read_recheck(team)[0]])
    expected = {
        "time": "now",
        "M": "0123456789abcdef",
        "wo": "work-a",
        "set": ["work-a", "work-b"],
        "overlapping": ["prior"],
        "zones": ["A"],
        "tests": [],
        "checkout": "failed",
        "error": "checkout refused",
        "batch": ["work-a"],
    }
    assert result == expected
    assert again["checkout"] == "failed"
    assert [json.loads(line) for line in (team.dir / "integration-results.jsonl").read_text().splitlines()] == [
        expected
    ]
    assert rechecking.cl.read_recheck(team) == [{**row, "checkout_failed": "now"}]
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Skippy", "NOTE")
    assert all((s in text for s in ("0123456789", "work-a", "work-b", "checkout refused", "stays pending")))
    after.assert_not_called()
    steps.assert_not_called()
    findings.assert_not_called()


def test_recheck_findings_exception_keeps_result_and_marks_done(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    team.log = Mock()
    row = {"time": "then", "M": "merge", "wo": "work", "overlapping": [], "zones": ["A"]}
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps({"wo": "work", "zone": "A"}))
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest"),
        patch.object(rechecking.cl, "recheck_steps", return_value=([], [])),
        patch.object(rechecking.cl, "step_results", return_value=[]),
        patch.object(rechecking.cl, "apply_recheck_findings", side_effect=ValueError("bad finding")),
        patch.object(rechecking.cl, "after_landing"),
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        result = rechecking.cl.recheck_one(team, [row])
    assert [json.loads(line) for line in (team.dir / "integration-results.jsonl").read_text().splitlines()] == [
        {"time": "now", "M": "merge", "wo": "work", "overlapping": [], "zones": ["A"], "tests": [], "batch": ["work"]}
    ]
    assert result["M"] == "merge"
    team.log.assert_called_once_with(
        {"time": "now", "wos": ["work"], "recheck_findings_error": "ValueError: bad finding"}
    )
    assert rechecking.cl.read_recheck(team) == [{**row, "done": "now"}]


def test_recheck_after_landing_holds_land_lock(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    row = {"time": "then", "M": "merge", "wo": "work", "overlapping": [], "zones": ["A"]}
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    (team.dir / "wo" / "work.landed.json").write_text(json.dumps({"wo": "work", "zone": "A"}))
    blocked = []

    check_lock = rechecking.lock_probe(blocked)
    with (
        patch.object(rechecking.cl, "itest_checkout", return_value=team.dir / "itest"),
        patch.object(rechecking.cl, "recheck_steps", return_value=([], [])),
        patch.object(rechecking.cl, "step_results", return_value=[]),
        patch.object(rechecking.cl, "apply_recheck_findings"),
        patch.object(rechecking.cl, "after_landing", side_effect=check_lock) as after,
        patch.object(rechecking.cl, "now", return_value="now"),
    ):
        rechecking.cl.recheck_one(team, [row])
    assert rechecking.cl.read_recheck(team) == [{**row, "done": "now"}]
    assert after.call_count == 1
    assert blocked == [True], "after_landing ran without the landing lock"


if __name__ == "__main__":
    selected = ["-k", " or ".join(sys.argv[1:])] if len(sys.argv) > 1 else []
    raise SystemExit(pytest.main([__file__, "-q", *selected]))
