"""The verdict a reviewer's return gives, as "PASS" or "FAIL" (review-verdicts).

A change-reviewer answers PASS, PASS WITH FINDINGS or FAIL; Kong's spec-guard-check answers CLEAR or
FINDINGS. Markdown markup and a leading "Verdict:" are ignored, so "**Verdict: PASS**" reads as PASS.
"""
import re

MARKUP = str.maketrans("", "", "*_`#>")
VERDICT_PREFIX = re.compile(r"^verdict:\s*", re.IGNORECASE)
VERDICTS = {
    "change-reviewer": (re.compile(r"^(PASS WITH FINDINGS|PASS|FAIL)\b"), "FAIL"),
    "spec-guard-check": (re.compile(r"^(CLEAR|FINDINGS)\b"), "FINDINGS"),
}


def review_verdict(text: str, reviewer: str) -> str | None:
    """"PASS" or "FAIL" from the first line that starts with one of reviewer's verdict words, else None."""
    word, failing = VERDICTS[reviewer]
    for line in text.splitlines():
        match = word.match(VERDICT_PREFIX.sub("", line.translate(MARKUP).strip(), count=1))
        if match:
            return "FAIL" if match.group(1) == failing else "PASS"
    return None
