#!/opt/homebrew/bin/python3 -u
"""Stage 5's compile batch rule: steps a recheck could not run count as one orc finding, kept open while any step
still refuses for its cause. It shares land-recheck-batch.py's loaded entry, team setup and faked environment."""
import importlib
import sys
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch

shared = importlib.import_module("land-recheck-batch")
cl = shared.cl

REFUSAL = "tool-check: REFUSED: the check could not run: tm is not on PATH"
OPEN_BATCH = {"id": "existing#1", "state": "open", "by": "recheck", "kind": "test",
              "test": "compile batch (the check could not run: tm is not on PATH)", "Ms": ["old"]}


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
    assert "--fixes" not in text
    assert "Route as a work order" not in text


def passing_closes_batch_finding(team, findings):
    assert len(findings) == 1, f"expected one finding, got {len(findings)}"
    assert findings[0]["state"] == "closed"
    assert findings[0]["closed_at"] == "cccccccccccc"
    assert findings[0]["reason"] == "no longer refused at M cccccccccc"
    team.notify.assert_not_called()


def still_refused_keeps_batch_open(team, findings):
    [batch] = [finding for finding in findings if finding["id"] == "existing#1"]
    assert batch["state"] == "open"
    assert not batch.get("closed")
    [refused_text] = [call.args[2] for call in team.notify.call_args_list if "test compile A (src/a)" in call.args[2]]
    assert "--fixes" not in refused_text and "Route as a work order" not in refused_text


def test_recheck_shared_tool_refusal():
    refused = [
        {"name": "compile A (src/a)", "result": "fail", "tail": ["zone-check: FAILS (src/a)", REFUSAL]},
        {"name": "compile B (src/b)", "result": "fail", "tail": [REFUSAL, "zone-check: FAILS (src/b)"]},
        {"name": "compile C (src/c)", "result": "fail", "tail": ["zone-check: FAILS (src/c)", REFUSAL]},
    ]
    refused_and_real = [
        {"name": "compile A (src/a)", "result": "fail", "tail": ["zone-check: FAILS (src/a)", REFUSAL]},
        {"name": "tests B (src/b)", "result": "fail", "tail": ["FAILED test_b"]},
    ]
    cases = [
        ("refusals_open_one_orc_finding", [], refused, refusal_opens_one_orc_finding),
        ("passing_closes_batch_finding", [OPEN_BATCH], [{"name": "compile A (src/a)", "result": "pass"}],
         passing_closes_batch_finding),
        ("still_refused_keeps_batch_open", [OPEN_BATCH], refused_and_real, still_refused_keeps_batch_open),
    ]
    failed = []
    for row_id, existing, tests, check in cases:
        try:
            with tempfile.TemporaryDirectory() as tmp:
                team = shared.setup(Path(tmp))
                (team.dir / "findings").mkdir()
                if existing:
                    cl.save_findings(team, "existing", existing)
                with shared.environment(team) as stack:
                    rows = shared.batch(team)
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
