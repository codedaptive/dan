"""score.extract_verdict: vectors for the "Verdict rule" of README.md (the docstring of replay_report/score.py)."""
import pytest

from replay_report.score import extract_verdict


@pytest.mark.parametrize("text, expected", [
    ("**VERDICT: FAIL**", "FAIL"),
    ("VERDICT: **FAIL**", "FAIL"),
    ("**VERDICT: PASS WITH FINDINGS. No tests ran.**", "PASS"),
    ("**Overall verdict: PASS**", "PASS"),
    ("## Title\n\n**Verdict: not determined.** neither PASS nor FAIL is justified", "UNKNOWN"),
    ("**FAIL.** The code is correct in both ports.", "FAIL"),
    ("Nothing to report.", "UNKNOWN"),
    ("VERDICT: RESCOPE", "FAIL"),
    # A stated verdict that is neither PASS, FAIL nor RESCOPE is UNKNOWN; a later FAIL on the line does not decide it.
    ("**VERDICT: NOT EXECUTABLE.** Nothing found that would make it a FAIL; it becomes a PASS WITH FINDINGS later.",
     "UNKNOWN"),
    ("VERDICT: BLOCKED", "UNKNOWN"),
])
def test_extract_verdict(text, expected):
    assert extract_verdict(text) == expected


def test_empty_text_unknown():
    assert extract_verdict("") == "UNKNOWN"


def test_fail_mentioned_in_prose_is_not_a_verdict():
    # extract.py's "any FAIL in the first 600 chars" fallback is not used.
    assert extract_verdict("## Review\n\nThis is neither PASS nor FAIL yet.") == "UNKNOWN"
