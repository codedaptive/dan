"""The findings in a reviewer's return, as record_review takes them (SPEC-tatertot-stage4 §4.2).

The return splits into blocks at blank lines, the verdict line and `Reasons:` or `Checks:` lines.
Both reviewers start each finding with its file:line: the change-reviewer writes "file:line, what is
wrong, what correct looks like" and a `Reason:` line (review-verdicts); Kong writes "`file:line`,
severity N, Reason:, what is wrong, what correct looks like". So inside a block a new finding
starts at a line led by a file:line (past markdown markup and a list marker such as `-`, `2.` or
`Finding 2:`) once the current one has its Reason line; before that, such a line is a
cross-reference and stays.
Only a segment with a Reason line is a finding; one without joins the finding before it in the
same block, and is dropped otherwise (a paragraph after the findings is not part of the last one).
`Reason:`, `Kind:` and `Severity:` (or `severity N`) marks, plain, bold or in backticks, are read
from any line of the finding, first match, and left out of its text; the rest of the text keeps its
bold and code marks, with whitespace collapsed.
"""
import re

from dan.hooks.review_record.verdict import review_verdict

MARKUP = str.maketrans("", "", "*_`#>")
# The label values are read with bold and code marks dropped, so `**Kind:** security` and
# `` `Reason:` x `` read as plain labels; the text keeps those marks.
LABEL_MARKUP = str.maketrans("", "", "*`")
REASON = re.compile(r"\bReason:\s*([A-Za-z-]*)", re.IGNORECASE)
KIND = re.compile(r"\bKind:\s*([A-Za-z-]+)", re.IGNORECASE)
SEVERITY = re.compile(r"\bSeverity:?\s*(\d+)", re.IGNORECASE)
# A mark in running text, with the bold or code marks around it and the comma Kong writes after it.
MARK = re.compile(r"[*`]*\b(?:Reason:[*`]*\s*[*`]*[A-Za-z-]*|Kind:[*`]*\s*[*`]*[A-Za-z-]+"
                  r"|Severity:?[*`]*\s*[*`]*\d+)[*`]*[,;]?", re.IGNORECASE)
HEADING = re.compile(r"^(Reasons|Checks):")
WHERE = re.compile(r"[\w./-]+:\d+")
LEADS_WITH_WHERE = re.compile(r"^(?:-\s+|\d+[.)]\s+|Finding\s+\d+[.:]\s*)?[\w./-]+:\d+", re.IGNORECASE)


def _ends_block(line: str, reviewer: str) -> bool:
    bare = line.translate(MARKUP).strip()
    return not bare or review_verdict(bare, reviewer) is not None or HEADING.match(bare) is not None


def _segments(lines: list[str], reviewer: str) -> list[tuple[list[str], bool]]:
    """The lines of each block, cut again before a file:line-led line once a Reason line is in; each
    with whether it continues the segment before it in the same block."""
    segments, current, inside = [], [], False
    for line in [*lines, ""]:
        if _ends_block(line, reviewer):
            segments.append((current, inside))
            current, inside = [], False
        elif LEADS_WITH_WHERE.match(line.translate(MARKUP).strip()) and REASON.search(" ".join(current)):
            segments.append((current, inside))
            current, inside = [line], True
        else:
            current.append(line)
    return [(segment, inside) for segment, inside in segments if segment]


def _finding(lines: list[str]) -> dict:
    """The fields of one finding's lines."""
    joined = "\n".join(lines)
    bare = joined.translate(LABEL_MARKUP)
    text = " ".join(MARK.sub("", joined).split())
    kind = KIND.search(bare)
    severity = SEVERITY.search(bare)
    return {"where": (WHERE.search(text) or [""])[0], "reason": REASON.search(bare).group(1),
            "kind": kind.group(1).lower() if kind else None, "text": text,
            "severity": int(severity.group(1)) if severity else None}


def review_findings(text: str, reviewer: str) -> list[dict]:
    """Every finding in the return, in order: where (file:line or ""), reason, kind (lower case or
    None), text and severity (int or None)."""
    groups: list[list[str]] = []
    for segment, inside in _segments(text.splitlines(), reviewer):
        if REASON.search("\n".join(segment)):
            groups.append(segment)
        elif inside and groups:
            groups[-1] = [*groups[-1], *segment]
    return [_finding(group) for group in groups]
