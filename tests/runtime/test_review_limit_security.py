import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))


@pytest.mark.parametrize(("text", "expected"), [
    ("FAIL\nReasons: code-wrong 1\nF1 a.py:3 bad\nReason: code-wrong", False),
    ("FAIL\nReasons: code-wrong 1\nF1 x.py:1 token leak\nReason: code-wrong  Kind: security", True),
    ("Reason: code-wrong\nKind: security", True),
    ("Reason: one Kind: security\nReason: two", False),
    ("FAIL", False),
    ("Reasons: none", False),
    ("Reason: code-wrong\nKIND:  SECURITY", True),
    ("Reason: one Kind: security\nReason: two Kind: security", True),
    ("Reason: one Kind: security-extra", True),
    ("Reason: one Kind: securityish", False),
])
def test_security_only(text, expected):
    from review_limit_security import security_only
    assert security_only(text) is expected
