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


def test_empty_counts():
    assert cl.finding_counts([], []) == {
        "total": 0, "findings": 0, "sent_back": 0, "kind": {}, "reason": {}, "by": {},
    }


def test_counts_findings_sent_back_and_order():
    findings = [
        {"kind": "comment", "by": "Kong", "also": ["Nagatha"], "what": "Reason: comment-false. x"},
        {"kind": "test", "by": "Nagatha", "what": "Reason: evidence-missing. x"},
        {"kind": "code", "by": "validation", "what": "x. Reason:code-wrong, y"},
        {"kind": "comment", "by": "recheck", "what": "Reason: needs-ruling Reason: code-wrong"},
        {"kind": "test", "by": "Kong", "what": "no tag"},
    ]
    sent = [{"findings": [
        {"where": "a:1", "severity": 3, "what": "Reason: comment-false. z"},
        {"where": "a:2", "severity": 2, "what": "Reason: code-wrong"},
        {"where": "a:3", "severity": 1, "what": "no tag"},
    ]}, {"findings": []}]
    result = cl.finding_counts(findings, sent)
    assert (result["total"], result["findings"], result["sent_back"]) == (8, 5, 3)
    assert list(result["kind"].items()) == [("(none)", 3), ("comment", 2), ("test", 2), ("code", 1)]
    assert list(result["reason"].items()) == [("(none)", 2), ("code-wrong", 2), ("comment-false", 2), ("evidence-missing", 1), ("needs-ruling", 1)]
    assert list(result["by"].items()) == [("Kong", 5), ("Nagatha", 1), ("recheck", 1), ("validation", 1)]


@pytest.mark.parametrize("what,reason", [
    ("Reason: comment-false. The doc", "comment-false"),
    ("x. Reason:code-wrong, y", "code-wrong"),
    ("Reason: needs-ruling Reason: code-wrong", "needs-ruling"),
    ("Reason: Mixed-Case!", "Mixed-Case"),
    ("Reason: 42", "(none)"),
    ("nothing", "(none)"),
    (None, "(none)"),
])
def test_reason_parsing(what, reason):
    result = cl.finding_counts([{"kind": "test", "by": "Kong", "what": what}], [])
    assert result["reason"] == {reason: 1}


@pytest.mark.parametrize("findings, expected", [
    pytest.param([{"what": "Reason: rule2_x more"}, {"what": "Reason: code-wrong. y"}],
                 {"rule2_x": 1, "code-wrong": 1}, id="digits-underscores-hyphens"),
    pytest.param([{"what": "Reason: no-print"}, {"what": "Reason: no-print2"}],
                 {"no-print": 1, "no-print2": 1}, id="digit-suffix"),
])
def test_distinct_reason_counts(findings, expected):
    result = cl.finding_counts(findings, [])
    assert result["reason"] == expected


def test_missing_and_non_string_kind_and_by_use_none():
    result = cl.finding_counts([{"what": "x"}, {"kind": 7, "by": None, "what": "x"}], [])
    assert result == {"total": 2, "findings": 2, "sent_back": 0,
                      "kind": {"(none)": 2}, "reason": {"(none)": 2}, "by": {"(none)": 2}}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
