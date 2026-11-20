import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))


def test_extracts_two_findings_and_security_metadata():
    from review_limit_findings import review_findings
    text = "FAIL\nReasons: code-wrong 1, code-wrong 1\nF1 bin/x.py:12 token is logged.\nReason: code-wrong  Kind: security  Severity: 2\n\nF2 share/y.py:3 wrong count.\nReason: code-wrong"
    assert review_findings(text, "cli") == [
        {"where": "bin/x.py:12", "reason": "code-wrong", "kind": "security", "severity": 2, "owner": "cli", "text": "F1 bin/x.py:12 token is logged."},
        {"where": "share/y.py:3", "reason": "code-wrong", "kind": None, "text": "F2 share/y.py:3 wrong count."},
    ]


@pytest.mark.parametrize(("text", "expected"), [
    ("FAIL\nReasons: none", []),
    ("PASS\nChecks: done\nF1 no location\nReason: needs-ruling\nKind: Security\nSeverity: 1", [{"where": "", "reason": "needs-ruling", "kind": "security", "severity": 1, "owner": "cli", "text": "F1 no location"}]),
    ("FAIL\nReasons: x 1\nF1 a.py:2 bad\nReason: code-wrong Kind: style Severity: 3", [{"where": "a.py:2", "reason": "code-wrong", "kind": "style", "text": "F1 a.py:2 bad"}]),
    ("FAIL\nF1 a.py:2 bad\nReason: code-wrong\nF2 b.py:4 bad\nReason: needs-ruling", [{"where": "a.py:2", "reason": "code-wrong", "kind": None, "text": "F1 a.py:2 bad"}, {"where": "b.py:4", "reason": "needs-ruling", "kind": None, "text": "F2 b.py:4 bad"}]),
    ("FAIL\nF1 x.py:1 bad\nReason: code-wrong Kind: security", [{"where": "x.py:1", "reason": "code-wrong", "kind": "security", "severity": None, "owner": "cli", "text": "F1 x.py:1 bad"}]),
    ("FAIL\nChecks: done\nF1 a.py:2 bad\nReason: code-wrong more detail", [{"where": "a.py:2", "reason": "code-wrong", "kind": None, "text": "F1 a.py:2 bad more detail"}]),
])
def test_finding_blocks_and_marks(text, expected):
    from review_limit_findings import review_findings
    assert review_findings(text, "cli") == expected
