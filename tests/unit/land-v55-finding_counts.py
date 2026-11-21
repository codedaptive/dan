"""Contracts for the pure findings counter."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_counts_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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
def test_finding_counts(findings, sent, expected, ordered):
    result = cl.finding_counts(findings, sent)
    assert {key: result[key] for key in expected} == expected
    for key, items in ordered.items():
        assert list(result[key].items()) == items
    if len(expected) == 6:
        assert len(result) == 6


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
