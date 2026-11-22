#!/opt/homebrew/bin/python3 -u
"""Stage 3 and rule 12 (Bob, 2026-11-17; creator #4622, D552): a security finding, whoever files it, never sends a work
order back, never refuses its next land and is not closed by the work order landing; it goes to the orchestrator at
once as a fix-forward for the owning zone. Other kinds hold as before. Git, findings and messages are faked; nothing
touches a repo. Kong's verdict and the orchestrator's REQUEST are
zone/tests/integration/test_land_stage3_security_fix_forward.py's, through cmd_finding and cmd_reviewed."""
import importlib
from types import SimpleNamespace
from unittest.mock import patch

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_security", run={"stdout": "", "stderr": "", "returncode": 0})

TIP = "t" * 40
REC = {"wo": "w1", "tip": TIP}
PREVIOUS = {"reviewers": {"Kong": "findings"}, "seen": {"Kong": [TIP]}}


def finding(kind, state="open", by="Kong", wo="w1", fid="f#1", time="2026-11-17T12:00:00"):
    return {"id": fid, "kind": kind, "state": state, "by": by, "also": [], "wos": [wo], "time": time,
            "zone": "cli", "where": "a.py:1", "what": "x"}


def test_an_open_security_finding_does_not_refuse_the_next_land():
    with patch.object(cl, "review_range", return_value=[]), \
            patch.object(cl, "all_findings", return_value=[finding("security")]):
        assert cl.reviewer_ranges(SimpleNamespace(), REC, PREVIOUS, ["Kong"]) == {}


def test_an_open_spec_finding_beside_it_still_refuses():
    with patch.object(cl, "review_range", return_value=[]), \
            patch.object(cl, "all_findings", return_value=[finding("security"), finding("spec", fid="f#2")]):
        try:
            cl.reviewer_ranges(SimpleNamespace(), REC, PREVIOUS, ["Kong"])
        except SystemExit:
            return
    raise AssertionError("not refused")


def test_open_holding_findings_leave_out_security_dropped_and_other_work_orders():
    items = [finding("security"), finding("spec", state="dropped", fid="f#2"), finding("layer", wo="w2", fid="f#3"),
             finding("test", fid="f#4")]
    with patch.object(cl, "all_findings", return_value=items):
        assert [f["id"] for f in cl.open_holding_findings(SimpleNamespace(), "w1")] == ["f#4"]


def test_a_finding_waits_for_the_verdict_unless_it_is_a_security_finding():
    pending = {"w1": {}, "w2": {}}
    assert cl.held_for_verdict(["w1", "w2"], pending, finding("spec")) is True
    assert cl.held_for_verdict(["w1"], pending, finding("security")) is False
    assert cl.held_for_verdict(["w1", "w3"], pending, finding("spec")) is False      # w3 is not under review
    assert cl.held_for_verdict([], pending, finding("spec")) is False


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
