"""The findings of a reviewer's FAIL, as record_review takes them (SPEC-tatertot-stage4 §4.2).

A finding is the paragraph that ends at its `Reason: <reason>` line (review-verdicts). The paragraph
starts after a blank line, the previous finding, the verdict line, or a `Reasons:` or `Checks:`
line. `Kind:` and `Severity:` marks sit on the Reason line or on lines of their own just after it;
they are read into the finding's fields and left out of its text.
"""
import re

from review_record_verdict import review_verdict

REASON = re.compile(r"\bReason:\s*(\S*)(.*)")
MARK_LINE = re.compile(r"^\s*(Kind|Severity):\s*\S+\s*$", re.IGNORECASE)
KIND = re.compile(r"\bKind:\s*(\S+)", re.IGNORECASE)
SEVERITY = re.compile(r"\bSeverity:\s*(\d+)", re.IGNORECASE)
HEADING = re.compile(r"^(Reasons|Checks):")
WHERE = re.compile(r"[\w./-]+:\d+")


def _starts_block(line: str, reviewer: str) -> bool:
    bare = line.translate(str.maketrans("", "", "*_`#>")).strip()
    return not bare or review_verdict(bare, reviewer) is not None or HEADING.match(bare) is not None


def _finding(lines: list[str], start: int, at: int, end: int, reviewer: str) -> dict:
    """The finding whose Reason line is lines[at]; its paragraph begins no earlier than start and
    its trailing mark lines end before end."""
    first = at
    while first > start and not _starts_block(lines[first - 1], reviewer):
        first -= 1
    reason = REASON.search(lines[at])
    marks = " ".join([reason.group(2), *lines[at + 1:end]])
    tail = SEVERITY.sub("", KIND.sub("", reason.group(2)))
    text = " ".join(part for part in (*(l.strip() for l in lines[first:at]),
                                      lines[at][:reason.start()].strip(), tail.strip()) if part)
    kind = KIND.search(marks)
    severity = SEVERITY.search(marks)
    return {"where": (WHERE.search(text) or [""])[0], "reason": reason.group(1),
            "kind": kind.group(1).lower() if kind else None, "text": text,
            "severity": int(severity.group(1)) if severity else None}


def review_findings(text: str, reviewer: str) -> list[dict]:
    """Every finding in the return, in order: where (file:line or ""), reason, kind (lower case or
    None), text and severity (int or None)."""
    lines = text.splitlines()
    findings, start, at = [], 0, 0
    while at < len(lines):
        if not REASON.search(lines[at]):
            at += 1
            continue
        end = at + 1
        while end < len(lines) and MARK_LINE.match(lines[end]):
            end += 1
        findings.append(_finding(lines, start, at, end, reviewer))
        start = at = end
    return findings
