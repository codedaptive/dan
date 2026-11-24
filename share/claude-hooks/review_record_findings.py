"""The findings of a reviewer's FAIL, as record_review takes them (SPEC-tatertot-stage4 §4.2).

A finding is the paragraph that ends at its `Reason: <reason>` line (review-verdicts). The paragraph
starts after a blank line, the previous finding, the verdict line, or a `Reasons:` or `Checks:`
line. `Kind:` and `Severity:` (or `severity N`) marks sit on the Reason line or on lines of their
own just after it. Kong's spec-guard-check writes what is wrong after the Reason line, so the
non-mark lines after a block's last Reason line, up to the block's end, belong to that finding;
lines between two Reason lines precede the second one and are its own. Marks are read into the
finding's fields and left out of its text.
"""
import re

from review_record_verdict import review_verdict

REASON = re.compile(r"\bReason:\s*([A-Za-z-]*)")
KIND = re.compile(r"\bKind:\s*([A-Za-z-]+)", re.IGNORECASE)
SEVERITY = re.compile(r"\bSeverity:?\s*(\d+)", re.IGNORECASE)
MARK_LINE = re.compile(r"^\s*(Kind:\s*\S+|Severity:?\s*\d+)\s*$", re.IGNORECASE)
# A mark in running text, with the backticks and the comma Kong writes around it.
MARK = re.compile(r"`?\b(?:Reason:\s*[A-Za-z-]*|(?i:Kind:\s*[A-Za-z-]+|Severity:?\s*\d+))`?[,;]?")
HEADING = re.compile(r"^(Reasons|Checks):")
WHERE = re.compile(r"[\w./-]+:\d+")


def _starts_block(line: str, reviewer: str) -> bool:
    bare = line.translate(str.maketrans("", "", "*_`#>")).strip()
    return not bare or review_verdict(bare, reviewer) is not None or HEADING.match(bare) is not None


def _block_tail(lines: list[str], end: int, reviewer: str) -> int:
    """Where the lines after a finding's marks stop belonging to it: at the block's end, or at
    end itself when another Reason line follows in the same block."""
    tail = end
    while tail < len(lines) and not _starts_block(lines[tail], reviewer):
        if REASON.search(lines[tail]):
            return end
        tail += 1
    return tail


def _finding(lines: list[str], start: int, at: int, end: int, tail: int, reviewer: str) -> dict:
    """The finding whose Reason line is lines[at]; its paragraph begins no earlier than start,
    its mark lines end before end and its trailing description before tail."""
    first = at
    while first > start and not _starts_block(lines[first - 1], reviewer):
        first -= 1
    marks = " ".join(lines[at:end])
    parts = (MARK.sub("", line) for line in (*lines[first:at + 1], *lines[end:tail]))
    text = " ".join(" ".join(part.split()) for part in parts if part.strip())
    kind = KIND.search(marks)
    severity = SEVERITY.search(marks)
    return {"where": (WHERE.search(text) or [""])[0], "reason": REASON.search(lines[at]).group(1),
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
        tail = _block_tail(lines, end, reviewer)
        findings.append(_finding(lines, start, at, end, tail, reviewer))
        start = at = tail
    return findings
