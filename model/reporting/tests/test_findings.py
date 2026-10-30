"""score.split_findings and score.is_blocking: FINDINGS_RULE and BLOCKING_RULE (replay_report/score.py, README.md)
on realistic final-message shapes."""
import pytest

from replay_report.score import is_blocking, split_findings

# Heading findings; list items inside a finding heading are its body; "### Checks" is not a finding and its
# unmarked list item is not one either. The verdict line and the summary before the first starter are not findings.
HEADINGS = """**VERDICT: FAIL**

The change mostly holds; two findings below.

### F1 — stale comment in the parser
**Severity: CRITICAL, blocking under comment-fidelity. Confidence: high.**

The comment at `Sources/Kit/Parser.swift:1083` names a cache the code no longer has.

- the comment says the cache is warmed at start
- nothing warms it

### F2 — fixture asymmetry
**Severity: medium, pre-existing. Confidence: high.**

See `tests/fixture.rs:40`.

### Checks
- ran the zone tests
"""

# Numbered items with indented **Severity:** lines under a plain "### Findings" heading.
NUMBERED = """VERDICT: **FAIL**

### Findings

1. **Stale doc comment — `zone/a.py:12`.**
   **Severity:** high

2. **Missing test for the empty input.**
   **Severity:** medium

5. **Accepted remainder — z.**
   **Severity:** informational
"""

# `- **F1 — CRITICAL ...:**` bullets.
BULLETS = """**VERDICT: FAIL**

- **F1 — CRITICAL — stale comment at `a.rs:625–627`:** the comment names the old cache.
- **F2 — LOW — naming:** `parse_x` reads as a parser.
"""

# **Blocking** / **Non-blocking** bold section labels; an unmarked item in a section is still a finding.
SECTIONS = """VERDICT: FAIL

**Blocking**

- **F-1, stale comment** in `x.rs:5588,5672-5679`.

**Non-blocking**

- **F-3** naming nit in `x.rs:12`.
- plain item, no marker
"""

# Heading section labels: the label is not a finding; the findings under it take its section.
HEADING_SECTIONS = """**VERDICT: FAIL**

## Blocking findings

### F1 — cache key ignores the locale
**Severity:** high

## Non-blocking notes

### F2 — log line wording
**Severity:** medium
"""


def test_heading_findings_split():
    fs = split_findings(HEADINGS)
    assert [f.title for f in fs] == ["### F1 — stale comment in the parser", "### F2 — fixture asymmetry"]
    assert all(f.section is None for f in fs)


def test_heading_finding_body_holds_its_list_items_and_starter():
    f1 = split_findings(HEADINGS)[0]
    assert f1.body.startswith("### F1 — stale comment in the parser")
    assert "Parser.swift:1083" in f1.body
    assert "nothing warms it" in f1.body
    assert "fixture asymmetry" not in f1.body


def test_numbered_items_split_under_plain_findings_heading():
    fs = split_findings(NUMBERED)
    assert [f.title[:2] for f in fs] == ["1.", "2.", "5."]
    assert "**Severity:** high" in fs[0].body
    assert "Missing test" not in fs[0].body


def test_f_bullets_split():
    fs = split_findings(BULLETS)
    assert len(fs) == 2
    assert fs[0].title.startswith("- **F1 — CRITICAL")
    assert fs[1].title.startswith("- **F2 — LOW")


def test_bold_section_labels_set_sections_and_are_not_findings():
    fs = split_findings(SECTIONS)
    assert [f.section for f in fs] == ["blocking", "non-blocking", "non-blocking"]
    assert fs[0].title.startswith("- **F-1, stale comment**")
    assert fs[2].title == "- plain item, no marker"


def test_heading_section_labels():
    fs = split_findings(HEADING_SECTIONS)
    assert [f.title for f in fs] == ["### F1 — cache key ignores the locale", "### F2 — log line wording"]
    assert [f.section for f in fs] == ["blocking", "non-blocking"]


def test_numbered_heading_counts_without_markers():
    fs = split_findings("**VERDICT: FAIL**\n\n### 1. Parser drops the token\nThe parser at `p.py:3` drops it.\n")
    assert [f.title for f in fs] == ["### 1. Parser drops the token"]


def test_plain_heading_and_plain_items_are_not_findings():
    assert split_findings("**VERDICT: PASS**\n\n## Summary\nAll good.\n\n- read the diff\n- read the tests\n") == []


def test_no_findings_in_text_without_starters():
    assert split_findings("**VERDICT: PASS**\n\nNothing to add.") == []


# ---------------------------------------------------------------- blocking

def _one(text: str):
    fs = split_findings(text)
    assert len(fs) == 1, [f.title for f in fs]
    return fs[0]


@pytest.mark.parametrize("text, blocking", [
    ("### F1 — x\n**Severity: CRITICAL, blocking under comment-fidelity. Confidence: high.**", True),
    ("### F2 — y\n**Severity: medium, pre-existing. Confidence: high.**", False),
    ("### FINDING F2: z (medium confidence, low severity)", False),
    ("### FINDING F1: w (low confidence, high severity)", True),
    ("5. **Accepted remainder — z.**\n   **Severity:** informational", False),
    ("**Non-blocking**\n- **F-3** naming nit", False),
    ("**Blocking**\n- **F-1, stale comment in the header**", True),
    ("1. The cache key ignores the locale.", True),
])
def test_is_blocking_vectors_fail(text, blocking):
    assert is_blocking(_one(text), "FAIL") is blocking


def test_unknown_verdict_judged_like_fail():
    f = _one("### F1 — x\n**Severity: CRITICAL, blocking under comment-fidelity. Confidence: high.**")
    assert is_blocking(f, "UNKNOWN") is True
    g = _one("### F2 — y\n**Severity: medium, pre-existing. Confidence: high.**")
    assert is_blocking(g, "UNKNOWN") is False


@pytest.mark.parametrize("text", [
    "### F1 — x\n**Severity: CRITICAL, blocking under comment-fidelity. Confidence: high.**",
    "**Blocking**\n- **F-1, stale comment in the header**",
    "1. The cache key ignores the locale.",
])
def test_pass_verdict_blocks_nothing(text):
    assert is_blocking(_one(text), "PASS") is False


def test_blocking_reads_only_its_own_block():
    # F1's starter + next 2 non-empty lines stay inside F1's block; F2's "LOW" does not make F1 non-blocking.
    f1, f2 = split_findings(BULLETS)
    assert is_blocking(f1, "FAIL") is True
    assert is_blocking(f2, "FAIL") is False


def test_heading_section_overrides_severity():
    f1, f2 = split_findings(HEADING_SECTIONS)
    assert is_blocking(f1, "FAIL") is True
    assert is_blocking(f2, "FAIL") is False
