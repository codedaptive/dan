# codechi:test rit
"""Contracts for the pure findings counter."""

import dan.landing.findings.counts as subject
import pytest


@pytest.mark.parametrize("receipts", [False, True], ids=["non-ccjin", "ccjin"])
@pytest.mark.parametrize(
    "findings,sent,expected,ordered,g2",
    [
        pytest.param(
            [],
            [],
            {"total": 0, "findings": 0, "sent_back": 0, "g2": 0, "kind": {}, "reason": {}, "by": {}},
            {},
            None,
            id="empty",
        ),
        pytest.param(
            [
                {"kind": "comment", "by": "Kong", "also": ["Nagatha"], "what": "Reason: comment-false. x"},
                {"kind": "test", "by": "Nagatha", "what": "Reason: evidence-missing. x"},
                {"kind": "code", "by": "validation", "what": "x. Reason:code-wrong, y"},
                {"kind": "comment", "by": "recheck", "what": "Reason: needs-ruling Reason: code-wrong"},
                {"kind": "test", "by": "Kong", "what": "no tag"},
            ],
            [
                {
                    "findings": [
                        {"where": "a:1", "severity": 3, "what": "Reason: comment-false. z"},
                        {"where": "a:2", "severity": 2, "what": "Reason: code-wrong"},
                        {"where": "a:3", "severity": 1, "what": "no tag"},
                    ]
                },
                {"findings": []},
            ],
            {"total": 8, "findings": 5, "sent_back": 3},
            {
                "kind": [("(none)", 3), ("comment", 2), ("test", 2), ("code", 1)],
                "reason": [
                    ("(none)", 2),
                    ("code-wrong", 2),
                    ("comment-false", 2),
                    ("evidence-missing", 1),
                    ("needs-ruling", 1),
                ],
                "by": [("Kong", 5), ("Nagatha", 1), ("recheck", 1), ("validation", 1)],
            },
            None,
            id="counts-and-order",
        ),
        pytest.param(
            [],
            [{"findings": [{"kind": "logic", "what": "Reason: code-wrong"}]}],
            {"total": 1, "sent_back": 1, "kind": {"logic": 1}},
            {},
            None,
            id="sent-back-kind",
        ),
        pytest.param(
            [{"kind": "test", "by": "Nagatha", "what": "Reason: code-wrong"}],
            [{"findings": [{"what": "Reason: comment-false"}]}],
            {
                "total": 5,
                "findings": 1,
                "sent_back": 1,
                "g2": 3,
                "kind": {"(none)": 1, "test": 1},
                "reason": {"code-wrong": 2, "comment-false": 2, "(none)": 1},
                "by": {"Kong": 1, "Nagatha": 1},
            },
            {},
            [
                {
                    "zone": "app",
                    "wo": "w1",
                    "unit": "a",
                    "review": "FAIL",
                    "time": "t1",
                    "findings": [
                        {"where": "a:1", "reason": "code-wrong", "kind": "logic"},
                        {"where": "a:2", "reason": "comment-false", "kind": "comment"},
                    ],
                },
                {
                    "zone": "app",
                    "wo": "w2",
                    "unit": "b",
                    "review": "FAIL",
                    "time": "t2",
                    "findings": [{"where": "b:1", "reason": "", "kind": "test"}],
                },
            ],
            id="g2-findings",
        ),
        *[
            pytest.param([{"kind": "test", "by": "Kong", "what": what}], [], {"reason": {reason: 1}}, {}, None, id=id)
            for what, reason, id in [
                ("Reason: comment-false. The doc", "comment-false", "reason-comment"),
                ("x. Reason:code-wrong, y", "code-wrong", "reason-code"),
                ("Reason: needs-ruling Reason: code-wrong", "needs-ruling", "reason-first"),
                ("Reason: Mixed-Case!", "Mixed-Case", "reason-case"),
                ("Reason: 42", "(none)", "reason-digits"),
                ("nothing", "(none)", "reason-absent"),
                (None, "(none)", "reason-none"),
            ]
        ],
        pytest.param(
            [{"what": "Reason: rule2_x more"}, {"what": "Reason: code-wrong. y"}],
            [],
            {"reason": {"rule2_x": 1, "code-wrong": 1}},
            {},
            None,
            id="digits-underscores-hyphens",
        ),
        pytest.param(
            [{"what": "Reason: no-print"}, {"what": "Reason: no-print2"}],
            [],
            {"reason": {"no-print": 1, "no-print2": 1}},
            {},
            None,
            id="digit-suffix",
        ),
        pytest.param(
            [{"what": "x"}, {"kind": 7, "by": None, "what": "x"}],
            [],
            {
                "total": 2,
                "findings": 2,
                "sent_back": 0,
                "g2": 0,
                "kind": {"(none)": 2},
                "reason": {"(none)": 2},
                "by": {"(none)": 2},
            },
            {},
            None,
            id="missing-non-string",
        ),
    ],
)
def test_finding_counts(findings, sent, expected, ordered, g2, receipts):
    options = {"g2": g2} if g2 is not None else {}
    result = (
        subject.finding_counts(findings, sent, receipts=True, **options)
        if receipts
        else subject.finding_counts(findings, sent, **options)
    )
    assert ("receipt" in result) == receipts
    if receipts and not findings:
        assert result["receipt"] == {}
    assert {key: result[key] for key in expected} == expected
    for key, items in ordered.items():
        assert list(result[key].items()) == items
    if len(expected) == 7:
        assert len(result) == (8 if receipts else 7)
