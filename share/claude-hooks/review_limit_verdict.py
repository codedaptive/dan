"""The verdict a change-reviewer's return gives (review-verdicts: PASS, PASS WITH FINDINGS or FAIL).

Markdown emphasis and a leading "Verdict:" are ignored so "**Verdict: PASS**" reads as PASS.
"""
import re

MARKUP = str.maketrans("", "", "*_`#>")
VERDICT_PREFIX = re.compile(r"^verdict:\s*", re.IGNORECASE)
VERDICT_WORD = re.compile(r"^(PASS WITH FINDINGS|PASS|FAIL)\b")


def review_verdict(text: str) -> str | None:
    """"PASS" or "FAIL" from the first line that starts with a verdict word, else None."""
    for line in text.splitlines():
        match = VERDICT_WORD.match(VERDICT_PREFIX.sub("", line.translate(MARKUP).strip(), count=1))
        if match:
            return "FAIL" if match.group(1) == "FAIL" else "PASS"
    return None
