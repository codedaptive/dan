#!/opt/homebrew/bin/python3 -u
"""Stage 5 batching with git, processes, notifications and team boundaries faked."""
import contextlib
import fcntl
import importlib
import json
import sys
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

cl = importlib.import_module("land-v55-setup").load_entry("cl_batch")

ROWS = [
    {"time": "t0", "M": "done", "wo": "done", "zones": ["D"], "overlapping": [], "done": "old"},
    {"time": "t1", "M": "aaaaaaaaaaaa", "wo": "one", "zones": ["A"], "overlapping": ["prior-a"],
     "files": ["a", "shared"], "set": ["one", "member"]},
    {"time": "t2", "M": "bbbbbbbbbbbb", "wo": "two", "zones": ["B"], "overlapping": ["prior-b"],
     "files": ["shared", "b"]},
    {"time": "tx", "M": "unrelated", "wo": "wait", "zones": ["X"], "overlapping": [], "files": ["x"]},
    {"time": "t3", "M": "cccccccccccc", "wo": "three", "zones": ["C"], "overlapping": ["prior-c"], "files": ["c"]},
]


def setup(root):
    team = SimpleNamespace(dir=root, repo=root / "repo", manifest="team.toml", landing="landing", v55=True,
                           notify=Mock(), log=Mock(), c=lambda key, default: "Orchestrator")
    (root / "recheck.jsonl").write_text("".join(json.dumps(row) + "\n" for row in ROWS))
    return team


def git(repo, *args, **kwargs):
    assert repo == team_repo[0]
    assert args[:2] == ("merge-base", "--is-ancestor")
    return SimpleNamespace(returncode=0 if args[2:] in (("aaaaaaaaaaaa", "cccccccccccc"),
                                                          ("bbbbbbbbbbbb", "cccccccccccc")) else 1)


team_repo = []


@contextlib.contextmanager
def environment(team):
    team_repo[:] = [team.repo]
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.object(cl, "halted", return_value=False))
        stack.enter_context(patch.object(cl, "runner_unmoved", return_value=False))
        stack.enter_context(patch.object(cl, "git", side_effect=git))
        stack.enter_context(patch.object(cl, "Lock", return_value=contextlib.nullcontext()))
        stack.enter_context(patch.object(cl, "FindingsLock", return_value=contextlib.nullcontext()))
        stack.enter_context(patch.object(cl, "landed_rec", side_effect=lambda t, w: {
            "wo": w, "zone": {"one": "A", "member": "A", "two": "B", "three": "C"}[w], "feature": w}))
        stack.enter_context(patch.object(cl, "now", return_value="finished"))
        yield stack


MOVE = {"time": "tm", "M": "move", "wo": "move", "zones": [], "overlapping": [], "move": True}


def test_recheck_ready():
    cases = [
        ("ancestors_leave_unrelated_pending", ROWS, [ROWS[1], ROWS[2], ROWS[4]]),
        ("nothing_pending", [ROWS[0]], None),
        ("move_first", [*ROWS, MOVE], [MOVE]),
    ]
    failed = []
    for row_id, rows, expected in cases:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                team = setup(Path(tmp))
                (team.dir / "recheck.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
                with environment(team):
                    assert cl.recheck_ready(team) == expected
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def batch(team):
    """The three pending ancestors of ROWS, as recheck_one takes them."""
    stored = cl.read_recheck(team)
    return [stored[1], stored[2], stored[4]]


def test_one_recheck_union_result_completion_without_slow_flag_report():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        with environment(team) as stack:
            rows = batch(team)
            stack.enter_context(patch.object(cl, "itest_checkout", return_value=team.dir / "itest"))
            stack.enter_context(patch.object(cl, "recheck_steps", return_value=([], [])))
            stack.enter_context(patch.object(cl, "team_env", return_value={}))
            stack.enter_context(patch.object(cl, "step_results", return_value=[]))
            stack.enter_context(patch.object(cl, "keep_recheck_logs"))
            recheck = stack.enter_context(patch.object(cl, "recheck_result", wraps=cl.recheck_result))
            after = stack.enter_context(patch.object(cl, "after_landing"))
            slow = stack.enter_context(patch.object(cl, "report_slow_tests"))
            stack.enter_context(patch.object(cl, "apply_recheck_findings"))
            cl.recheck_one(team, rows)
        recheck.assert_called_once()
        union = recheck.call_args.args[2]
        assert union["zones"] == ["A", "B", "C"]
        assert union["files"] == ["a", "shared", "b", "c"]
        assert union["M"] == "cccccccccccc"
        [record] = [json.loads(line) for line in (team.dir / "integration-results.jsonl").read_text().splitlines()]
        assert record["batch"] == ["one", "two", "three"]
        assert record["M"] == "cccccccccccc" and record["zones"] == ["A", "B", "C"]
        saved = cl.read_recheck(team)
        assert [saved[i].get("done") for i in (1, 2, 4)] == ["finished", "finished", "finished"]
        assert "done" not in saved[3]
        assert [[r["wo"] for r in c.args[1]] for c in after.call_args_list] == [["one", "member"], ["two"], ["three"]]
        slow.assert_not_called()


def test_slow_batch_reports_only_slow_stage2_source_and_files():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        with environment(team) as stack:
            rows = batch(team)
            records = {"one": {"zone": "A", "stage2_tests_s": 1000, "files": ["a", "shared"]},
                       "two": {"zone": "B", "stage2_tests_s": 100, "files": ["b"]},
                       "three": {"zone": "C"}}
            stack.enter_context(patch.object(cl, "landed_rec", side_effect=lambda team, wo: records.get(wo, {})))
            stack.enter_context(patch.object(cl, "itest_checkout", return_value=team.dir / "itest"))
            flag = {"total_s": 960.0}
            stack.enter_context(patch.object(cl, "recheck_result", return_value={
                "time": "finished", "M": "cccccccccccc", "tests": [], "slow_tests": flag}))
            slow = stack.enter_context(patch.object(cl, "report_slow_tests"))
            stack.enter_context(patch.object(cl, "apply_recheck_findings"))
            stack.enter_context(patch.object(cl, "after_landing"))
            cl.recheck_one(team, rows)
        slow.assert_called_once_with(team, flag, "one, two, three recheck at M cccccccccc", "Stage 5",
            {"wo": "one", "zone": "A", "stage": 5, "commit": "cccccccccccc"}, ["a", "shared"])


def test_checkout_failure_keeps_batch_pending_and_notifies_once():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        with environment(team) as stack:
            rows = batch(team)
            stack.enter_context(patch.object(cl, "itest_checkout", side_effect=cl.CheckoutFailed("cccccccccccc", "bad checkout")))
            cl.recheck_one(team, rows)
            saved = cl.read_recheck(team)
            assert all("done" not in saved[i] for i in (1, 2, 4))
            assert "checkout_failed" not in saved[1] and "checkout_failed" not in saved[2]
            assert saved[4]["checkout_failed"] == "finished"
            cl.recheck_one(team, [saved[1], saved[2], saved[4]])
        team.notify.assert_called_once()
        assert all(wo in team.notify.call_args.args[2] for wo in ("one", "two", "three"))


def test_checkout_and_result_hold_the_itest_lock():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        checks = []
        def locked(*args):
            with (team.dir / "itest.lock").open("r+") as other:
                try:
                    fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    checks.append(True)
                else:
                    checks.append(False)
                    fcntl.flock(other, fcntl.LOCK_UN)
        def checkout(*args):
            locked()
            return team.dir / "itest"
        def result(*args):
            locked()
            return {"time": "finished", "M": "cccccccccccc", "wo": "three", "zones": ["A", "B", "C"],
                    "overlapping": [], "tests": []}
        with environment(team) as stack:
            rows = batch(team)
            stack.enter_context(patch.object(cl, "itest_checkout", side_effect=checkout))
            stack.enter_context(patch.object(cl, "recheck_result", side_effect=result))
            stack.enter_context(patch.object(cl, "report_slow_tests"))
            stack.enter_context(patch.object(cl, "apply_recheck_findings"))
            stack.enter_context(patch.object(cl, "after_landing"))
            cl.recheck_one(team, rows)
        assert checks == [True, True]


def run_failure(name, owner, zone, overlapping):
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        (team.dir / "findings").mkdir()
        with environment(team) as stack:
            rows = batch(team)
            stack.enter_context(patch.object(cl, "itest_checkout", return_value=team.dir / "itest"))
            stack.enter_context(patch.object(cl, "recheck_result", return_value={
                "time": "finished", "M": "cccccccccccc", "wo": "three", "zones": ["A", "B", "C"],
                "overlapping": ["prior-a", "prior-b", "prior-c"], "tests": [{"name": name, "result": "fail"}]}))
            stack.enter_context(patch.object(cl, "report_slow_tests"))
            stack.enter_context(patch.object(cl, "after_landing"))
            cl.recheck_one(team, rows)
        findings = list(cl.all_findings(team))
        assert len(findings) == 1
        finding = findings[0]
        assert finding["wos"] == [owner, overlapping]
        assert finding["zone"] == zone
        assert finding["Ms"] == ["cccccccccccc"]
        assert "at M cccccccccc" in finding["what"]
        assert finding["state"] == "open" and finding["kind"] == "test"


def test_recheck_failure_attribution():
    cases = [
        ("failing_zone", "tests B (src/b)", "two", "B", "prior-b"),
        ("failing_compile", "compile B (src/b)", "two", "B", "prior-b"),
        ("failing_rit", "rits B (src/b)", "two", "B", "prior-b"),
        ("unknown_step", "type check", "three", "C", "prior-c"),
        ("unreached_zone", "rits Z (src/z)", "three", "C", "prior-c"),
    ]
    failed = []
    for row_id, name, owner, zone, overlapping in cases:
        try:
            run_failure(name, owner, zone, overlapping)
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def refusal_opens_one_orc_finding(team, findings):
    assert len(findings) == 1, f"expected one finding, got {len(findings)}"
    finding = findings[0]
    assert finding["zone"] == "orc"
    assert "the check could not run: tm is not on PATH" in finding["test"]
    assert "the check could not run: tm is not on PATH" in finding["where"]
    assert finding["state"] == "open"
    assert finding["kind"] == "test"
    assert finding["Ms"] == ["cccccccccccc"]
    team.notify.assert_called_once()
    recipient, kind, text = team.notify.call_args.args
    assert recipient == "Orchestrator"
    assert kind == "REQUEST"
    assert text.startswith("FIX-FORWARD ")
    assert "tm is not on PATH" in text


def passing_closes_batch_finding(team, findings):
    assert len(findings) == 1, f"expected one finding, got {len(findings)}"
    assert findings[0]["state"] == "closed"
    assert findings[0]["closed_at"] == "cccccccccccc"
    team.notify.assert_not_called()


def test_recheck_shared_tool_refusal():
    refused = [
        {"name": "compile A (src/a)", "result": "fail", "tail": [
            "zone-check: FAILS (src/a)",
            "tool-check: REFUSED: the check could not run: tm is not on PATH"]},
        {"name": "compile B (src/b)", "result": "fail", "tail": [
            "tool-check: REFUSED: the check could not run: tm is not on PATH",
            "zone-check: FAILS (src/b)"]},
        {"name": "compile C (src/c)", "result": "fail", "tail": [
            "zone-check: FAILS (src/c)",
            "tool-check: REFUSED: the check could not run: tm is not on PATH"]},
    ]
    open_batch = {"id": "existing#1", "state": "open", "by": "recheck", "kind": "test",
                  "test": "compile batch (the check could not run: tm is not on PATH)", "Ms": ["old"]}
    cases = [
        ("refusals_open_one_orc_finding", [], refused, refusal_opens_one_orc_finding),
        ("passing_closes_batch_finding", [open_batch], [{"name": "compile A (src/a)", "result": "pass"}],
         passing_closes_batch_finding),
    ]
    failed = []
    for row_id, existing, tests, check in cases:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                team = setup(Path(tmp))
                (team.dir / "findings").mkdir()
                if existing:
                    cl.save_findings(team, "existing", existing)
                with environment(team) as stack:
                    rows = batch(team)
                    stack.enter_context(patch.object(cl, "itest_checkout", return_value=team.dir / "itest"))
                    stack.enter_context(patch.object(cl, "recheck_result", return_value={
                        "time": "finished", "M": "cccccccccccc", "wo": "three", "zones": ["A", "B", "C"],
                        "overlapping": ["prior-a", "prior-b", "prior-c"], "tests": tests}))
                    stack.enter_context(patch.object(cl, "report_slow_tests"))
                    stack.enter_context(patch.object(cl, "after_landing"))
                    cl.recheck_one(team, rows)
                check(team, list(cl.all_findings(team)))
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def existing_finding_after_batch(result, commits):
    with tempfile.TemporaryDirectory() as tmp:
        team = setup(Path(tmp))
        (team.dir / "findings").mkdir()
        finding = {"id": "existing#1", "state": "open", "by": "recheck", "kind": "test",
                   "test": "tests B (src/b)", "Ms": commits}
        cl.save_findings(team, "existing", [finding])
        with environment(team) as stack:
            rows = batch(team)
            stack.enter_context(patch.object(cl, "itest_checkout", return_value=team.dir / "itest"))
            stack.enter_context(patch.object(cl, "recheck_result", return_value={
                "time": "finished", "M": "cccccccccccc", "wo": "three", "zones": ["A", "B", "C"],
                "overlapping": ["prior-a", "prior-b", "prior-c"],
                "tests": [{"name": "tests B (src/b)", "result": result}]}))
            stack.enter_context(patch.object(cl, "report_slow_tests"))
            stack.enter_context(patch.object(cl, "after_landing"))
            cl.recheck_one(team, rows)
        findings = list(cl.all_findings(team))
        assert len(findings) == 1
        team.notify.assert_not_called()
        return findings[0]


def test_recheck_existing_finding():
    cases = [
        ("add_batch_commit", "fail", ["old"], {"Ms": ["old", "cccccccccccc"], "state": "open"}),
        ("no_duplicate_commit", "fail", ["old", "cccccccccccc"],
         {"Ms": ["old", "cccccccccccc"], "state": "open"}),
        ("passing_closes", "pass", ["old"],
         {"state": "closed", "closed_at": "cccccccccccc", "closed": "finished"}),
    ]
    failed = []
    for row_id, result, commits, expected in cases:
        try:
            finding = existing_finding_after_batch(result, commits)
            for key, value in expected.items():
                assert finding[key] == value
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


if __name__ == "__main__":
    failures = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    print(f"{failures} failed")
    sys.exit(bool(failures))
