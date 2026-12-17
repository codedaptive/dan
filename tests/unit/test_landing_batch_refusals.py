# codechi:test zit
"""A broken check is one refusal, even if several zones report it."""
import pytest
from dan.landing.recheck.findings import apply_recheck_findings
from dan.landing.review.findings import all_findings, save_findings
from dan.testing.landing_review import review_case

CAUSE = "the check could not run: cctao is not on PATH"
BATCH = f"compile batch ({CAUSE})"


@pytest.mark.parametrize("modes,existing,expected", [
    (["refusal", "refusal", "refusal"], False, "open"),
    (["refusal", "refusal", "skipped"], False, "open"),
    (["pass", "pass", "pass"], True, "closed"),
    (["pass-marker", "pass"], True, "closed"),
    (["refusal", "real", "pass"], True, "mixed"),
])
def test_recheck_refusals(shared_files, modes, existing, expected):
    team, ports = review_case(shared_files)
    team.cfg["orchestrator"] = "Orchestrator"
    row = {"M": "0123456789abc", "wo": "a", "overlapping": ["b"]}
    if existing:
        save_findings(team, "existing", [dict(id="existing#1", state="open", by="recheck", kind="test",
                                               test=BATCH, Ms=["old"])], ports=ports)
    tests = []
    for index, mode in enumerate(modes):
        result = "pass" if mode.startswith("pass") else "skipped" if mode == "skipped" else "fail"
        tail = [f"tool-check: REFUSED: {CAUSE}"] if mode in ("refusal", "pass-marker") else []
        tests.append(dict(name=f"tests {index}", result=result, tail=tail))
    apply_recheck_findings(team, row, lambda test: (row, {"wo": "a", "zone": "a"}), tests, "now", ports=ports)
    rows = list(all_findings(team, ports=ports))
    batch, = [finding for finding in rows if finding["test"] == BATCH]
    if expected == "closed":
        assert batch["state"] == "closed" and batch["closed_at"] == row["M"]
        assert batch["reason"] == "no longer refused at M 0123456789"
        team.notify.assert_not_called()
        return
    assert batch["state"] == "open"
    if expected == "open":
        assert len(rows) == 1 and batch["zone"] == "orc" and batch["Ms"] == [row["M"]]
        team.notify.assert_called_once()
        assert team.notify.call_args.args[:2] == ("Orchestrator", "REQUEST")
    text, = [notice.args[2] for notice in team.notify.call_args_list if CAUSE in notice.args[2]]
    assert text.startswith("FIX-FORWARD ") and "--fixes" not in text and "Route as a work order" not in text
