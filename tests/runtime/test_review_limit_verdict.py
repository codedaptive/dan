import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from review_limit_verdict import review_verdict


@pytest.mark.parametrize(("text", "expected"), [
    ("FAIL\nReasons: code-wrong 1", "FAIL"),
    ("**Verdict: PASS**", "PASS"),
    ("## PASS WITH FINDINGS", "PASS"),
    ("Verdict: FAIL.", "FAIL"),
    (" > _`#Verdict: FAIL`_", "FAIL"),
    ("  vErDiCt:  PASS!", "PASS"),
    ("Some text\nNOTE zone: x FAIL\nPASS", "PASS"),
    ("PASSED all", None),
    ("FAILURE", None),
    ("pass\nfail", None),
    ("I could not decide", None),
    ("", None),
    ("Checks: ...\nFAIL\n...\nPASS", "FAIL"),
])
def test_review_verdict_first_matching_line(text, expected):
    assert review_verdict(text) == expected
