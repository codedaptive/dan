"""Contracts for the pure findings counter."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_counts_unit")


@pytest.mark.parametrize("receipts", [False, True], ids=["non-ccjin", "ccjin"])
@pytest.mark.parametrize("findings,sent,expected,ordered", [
    pytest.param([], [], {"total": 0, "findings": 0, "sent_back": 0, "kind": {}, "reason": {}, "by": {}}, {}, id="empty"),
    pytest.param([
        {"kind": "comment", "by": "Kong", "also": ["Nagatha"], "what": "Reason: comment-false. x"},
        {"kind": "test", "by": "Nagatha", "what": "Reason: evidence-missing. x"},
        {"kind": "code", "by": "validation", "what": "x. Reason:code-wrong, y"},
        {"kind": "comment", "by": "recheck", "what": "Reason: needs-ruling Reason: code-wrong"},
        {"kind": "test", "by": "Kong", "what": "no tag"},
    ], [{"findings": [
        {"where": "a:1", "severity": 3, "what": "Reason: comment-false. z"},
        {"where": "a:2", "severity": 2, "what": "Reason: code-wrong"},
        {"where": "a:3", "severity": 1, "what": "no tag"},
    ]}, {"findings": []}], {"total": 8, "findings": 5, "sent_back": 3}, {
        "kind": [("(none)", 3), ("comment", 2), ("test", 2), ("code", 1)],
        "reason": [("(none)", 2), ("code-wrong", 2), ("comment-false", 2), ("evidence-missing", 1), ("needs-ruling", 1)],
        "by": [("Kong", 5), ("Nagatha", 1), ("recheck", 1), ("validation", 1)],
    }, id="counts-and-order"),
    *[pytest.param([{"kind": "test", "by": "Kong", "what": what}], [], {"reason": {reason: 1}}, {}, id=id)
      for what, reason, id in [
        ("Reason: comment-false. The doc", "comment-false", "reason-comment"),
        ("x. Reason:code-wrong, y", "code-wrong", "reason-code"),
        ("Reason: needs-ruling Reason: code-wrong", "needs-ruling", "reason-first"),
        ("Reason: Mixed-Case!", "Mixed-Case", "reason-case"),
        ("Reason: 42", "(none)", "reason-digits"),
        ("nothing", "(none)", "reason-absent"),
        (None, "(none)", "reason-none"),
    ]],
    pytest.param([{"what": "Reason: rule2_x more"}, {"what": "Reason: code-wrong. y"}], [],
                 {"reason": {"rule2_x": 1, "code-wrong": 1}}, {}, id="digits-underscores-hyphens"),
    pytest.param([{"what": "Reason: no-print"}, {"what": "Reason: no-print2"}], [],
                 {"reason": {"no-print": 1, "no-print2": 1}}, {}, id="digit-suffix"),
    pytest.param([{"what": "x"}, {"kind": 7, "by": None, "what": "x"}], [],
                 {"total": 2, "findings": 2, "sent_back": 0, "kind": {"(none)": 2},
                  "reason": {"(none)": 2}, "by": {"(none)": 2}}, {}, id="missing-non-string"),
])
def test_finding_counts(findings, sent, expected, ordered, receipts):
    result = cl.finding_counts(findings, sent, receipts=True) if receipts else cl.finding_counts(findings, sent)
    assert ("receipt" in result) == receipts
    if receipts and not findings:
        assert result["receipt"] == {}
    assert {key: result[key] for key in expected} == expected
    for key, items in ordered.items():
        assert list(result[key].items()) == items
    if len(expected) == 6:
        assert len(result) == (7 if receipts else 6)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
