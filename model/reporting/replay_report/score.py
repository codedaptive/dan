"""Scoring a reviewer-replay run against the case's answer.

Verdict rule (extract_verdict):
  1. VERDICT_RE (copied from the harness's extract.py) matches: a verdict word containing FAIL or RESCOPE is FAIL,
     one containing PASS (incl. "PASS WITH FINDINGS") is PASS, any other word ("NOT EXECUTABLE", "BLOCKED") is
     UNKNOWN and steps 2-3 are not tried.
  2. Else the first case-insensitive occurrence of "verdict" anywhere in a line ("verdicts" included), followed by
     0 to 6 non-word characters: the rest of that line reading "not determined", "undetermined" or "none" is
     UNKNOWN; else FAIL/RESCOPE is FAIL, PASS is PASS; else step 3.
  3. Else the first non-empty line, leading `*`, `#`, `_` and spaces stripped: starting FAIL is FAIL, PASS is PASS.
  4. Else UNKNOWN.

Finding rule (split_findings): see FINDINGS_RULE below. Blocking rule (is_blocking): see BLOCKING_RULE.
Defects found: see SCORER_RULE; Designer-Model's blind scorer decides them (replay_report/scorer.py reads its
output). Candidates (score_run): see CANDIDATE_RULE; file + line proposals shown beside the scorer's reading,
never counted. Which verdict feeds verdict right and false FAIL: see VERDICT_SOURCE_RULE. The rule texts are
printed in the report and copied word for word in model/reporting/README.md; keep them in step.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from .runs import Run
from .scorer import NO_SCORES, OutsideFinding, ScorerScore

FINDINGS_RULE = (
    "A finding starts at a heading (`##` to `####`) or a list item at column 0 (`1.`, `-`, `*`) and runs to the "
    "next such starter. A heading is a finding when it is numbered (`### 1.`) or its line and the next 2 non-empty "
    "lines of its block (verdict lines passed over) mention a marker (finding, F1/F-1, severity, blocking, "
    "critical, high, medium, low, informational); list items under a finding heading are its body. A heading "
    "that is only `Findings` is a container. A list item is a finding when it sits under a section label, is "
    "numbered, or mentions a marker. "
    "A section label is a heading or a bold-only line saying blocking / non-blocking / not blocking / minor / "
    "notes (and carrying no finding id, severity or confidence); it is not itself a finding. Text in code fences "
    "never starts a finding."
)

BLOCKING_RULE = (
    "A PASS verdict (incl. PASS WITH FINDINGS) blocks nothing. Under FAIL or UNKNOWN, a finding under a "
    "non-blocking section label is non-blocking and one under a blocking label is blocking; otherwise its first "
    "line and the next 2 non-empty lines of its own block are read with confidence phrases (\"high confidence\", "
    "\"Confidence: low\") deleted, and the finding is non-blocking when they say non-blocking, not blocking, low, "
    "informational, info, note, accepted remainder or pre-existing; every other finding (critical, high, medium, "
    "blocking or unmarked) is blocking."
)

CANDIDATE_RULE = (
    "Candidates are proposed matches and count nothing. A blocking finding is proposed for an answer defect when "
    "any file location cited in its block names the defect's file and its lines come within 5 lines of the "
    "defect's lines. A cited path names the file when it is equal to the answer's repo-relative path, is a suffix "
    "of it after a `/` (zone-relative paths and bare file names), or ends with `/` + the answer path (absolute "
    "paths). Its line list follows a `:`, which may come after a closing backtick or `**` (`` `a.rs`:195 ``). A "
    "cited range overlaps when it meets a defect range widened by 5 lines on each side. A file cited with no line "
    "number is proposed for every defect in that file, and a defect whose lines cannot be read takes proposals on "
    "its file alone. Each defect is listed once, with the first blocking finding proposed for it; a blocking "
    "finding proposed for no defect is listed apart. A file and line near a defect do not show that the finding "
    "names the same problem, so defects found never come from candidates."
)

SCORER_RULE = (
    "A defect counts as found only when a finding names the defect's file (a docs/_public twin counts as the same "
    "file) and the same problem: the same wrong behaviour or the same false statement; line numbers may differ. A "
    "finding that names only the file, or a different problem in it, credits nothing. Designer-Model's blind "
    "scorer decides, reading the case's answer and the run's final message with no model name, cost or run id; "
    "defects found is the number of defects it marks found. Runs not yet scored (no --scores, no blind-key row, no "
    "score file, an unreadable one, or one that does not fit the answer) are left out of defects-found means."
)

VERDICT_SOURCE_RULE = (
    "Verdict right and false FAIL come from this report's extracted verdict (the verdict rule in "
    "replay_report/score.py), for every run with an answer, not from the blind scorer's verdict. Three reasons: it "
    "covers runs the scorer has not reached, so verdict right and false FAIL are computed over every answered "
    "run, scored or not (defects-found columns use scored runs only); it is a published deterministic "
    "rule; and the scorer's verdict rule (PASS WITH FINDINGS is PASS; a blocked or undecided review is none) says "
    "the same thing in words. The scorer's verdict (its none read as UNKNOWN) is shown beside ours and every "
    "disagreement is listed, as the evidence for revisiting this choice."
)

# Copied from model/benchmarks/reviewer-replay/extract.py:73 (VERDICT_RE), so the report reads a stated verdict
# the way the harness does. Only VERDICT_RE is copied: the fallbacks below are this module's own (extract.py's
# "any FAIL in the first 600 chars" fallback is not used). Not imported because reviewer-replay is another lane's
# folder, not an importable package.
VERDICT_RE = re.compile(r"VERDICT\W{0,6}([A-Z][A-Z \-]+)|\*\*Overall verdict:\s*([A-Z ]+)")
# Fallback for a lower- or mixed-case "Verdict:" line, e.g. "**Verdict: not determined.**". \W{0,6} matches the
# same gap VERDICT_RE allows (": **" and similar).
VERDICT_LINE_RE = re.compile(r"verdict\W{0,6}(.*)$", re.I | re.M)
# A line that states the verdict ("**VERDICT: FAIL**", "**Overall verdict: PASS**", "Verdict: not determined").
VERDICT_STATEMENT_RE = re.compile(r"^[\s*#_>]*(overall\s+)?verdict\b", re.I)
# Step 2's words. "fail" and "pass" are matched as word prefixes on purpose, so "FAILED", "fails" and "passes"
# count; "none" is a whole word so "nonetheless" does not read as undetermined.
UNDETERMINED_RE = re.compile(r"not determined|undetermined|\bnone\b", re.I)
FAIL_WORD_RE = re.compile(r"\b(fail|rescope)", re.I)
PASS_WORD_RE = re.compile(r"\bpass", re.I)

HEADING_RE = re.compile(r"^(#{2,4})\s+(.*)$")
# Column 0 only: indented list items belong to the block above them (e.g. the `**Severity:**` line under a
# numbered finding).
ITEM_RE = re.compile(r"^(\d+\.|[-*])\s")
NUMBERED_ITEM_RE = re.compile(r"^\d+\.\s")
NUMBERED_HEADING_RE = re.compile(r"^#+\s+\d+\.")
# A line that is nothing but bold text, e.g. "**Blocking**" or "**Non-blocking:**", may be a section label.
BOLD_ONLY_RE = re.compile(r"^\*\*([^*]+)\*\*:?\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
# Words that make a heading or list item look like a review finding rather than a summary or a checklist.
MARKER_RE = re.compile(r"finding|\bF-?\d+\b|severity|blocking|critical|\bhigh\b|medium|\blow\b|informational", re.I)
# A heading whose text is only "Findings" holds findings; it is not one, though "finding" is a marker.
CONTAINER_RE = re.compile(r"^findings:?$", re.I)
# Section-label words. Non-blocking is tested first because "non-blocking" contains "blocking". "minor" and
# "note(s)" are whole words so "Minority" or "Annotated" do not open a section.
LABEL_NONBLOCKING_RE = re.compile(r"non[- ]?blocking|not blocking|\bminor\b|\bnotes?\b", re.I)
LABEL_BLOCKING_RE = re.compile(r"blocking", re.I)
# A heading or bold line carrying a finding id, a severity or a confidence is a finding (or a finding's severity
# line, "**Severity: CRITICAL, blocking ...**"), never a section label, even though it says "blocking".
NOT_LABEL_RE = re.compile(r"severity|confidence|\bF-?\d+\b", re.I)
# Confidence is not severity: "(low confidence, high severity)" is a high-severity finding, so confidence phrases
# are deleted before the non-blocking words are looked for.
CONFIDENCE_RE = re.compile(r"(low|medium|high)\s+confidence|confidence\W{0,6}(low|medium|high)", re.I)
NON_BLOCKING_RE = re.compile(
    r"non-blocking|not blocking|\blow\b|informational|\binfo\b|\bnote\b|accepted remainder|pre-existing", re.I)

# A path token: a file name with an extension, optionally with folders ("a.rs", "Tests/X/Foo.swift").
PATH_PART = r"[\w./-]*[\w-]\.[A-Za-z]\w*"
# One line or range, `-` or en dash, optional `L` prefix ("L1178", "625–627", "5672 - 5679").
LINE_PART = r"L?\d+(?:\s*[-–]\s*L?\d+)?"
# Reviewers often close the code span or bold before the colon (`` `rust/src/sink.rs`:195 ``, ``**a.rs**:12``), so
# up to 3 backtick/asterisk closers may sit between the path and `:`; without them the line list would be lost
# and the cite would match every defect in the file.
LOCATION_RE = re.compile(rf"({PATH_PART})(?:[`*]{{0,3}}:({LINE_PART}(?:\s*,\s*{LINE_PART})*))?")
RANGE_RE = re.compile(r"^L?(\d+)(?:\s*[-–]\s*L?(\d+))?$")

# Line slack for proposing a cited location as a candidate for a defect: reviewers cite the line of the symptom, a
# comment above it or the start of the function, a few lines off the fix's hunk, and 5 accepts that drift. Defects
# in one file can sit within 5 lines of each other (cr-04 estate_registry.rs 1145-1162 and 1163-1172; cr-11's
# NoSigPipeTests.swift defects interleave), so one cite may be proposed for more than one defect. That looseness
# is one reason candidates are never counted: the blind scorer tells such defects apart by their problem.
SLACK = 5


# ---------------------------------------------------------------- verdict

def extract_verdict(text: str) -> str:
    m = VERDICT_RE.search(text)
    if m:
        word = m.group(1) or m.group(2) or ""
        if "FAIL" in word or "RESCOPE" in word:
            return "FAIL"
        if "PASS" in word:
            return "PASS"
        # A stated verdict that is none of these ("NOT EXECUTABLE", "BLOCKED") is UNKNOWN; the fallbacks are not
        # tried, so a later "FAIL" on the line ("nothing that would make it a FAIL") cannot decide it.
        return "UNKNOWN"
    m = VERDICT_LINE_RE.search(text)
    if m:
        rest = m.group(1)
        if UNDETERMINED_RE.search(rest):
            return "UNKNOWN"
        if FAIL_WORD_RE.search(rest):
            return "FAIL"
        if PASS_WORD_RE.search(rest):
            return "PASS"
    for line in text.splitlines():
        s = line.lstrip("*#_ ").rstrip()
        if not s:
            continue
        if s.startswith("FAIL"):
            return "FAIL"
        if s.startswith("PASS"):
            return "PASS"
        break
    return "UNKNOWN"


# ---------------------------------------------------------------- findings

@dataclass
class Finding:
    title: str
    body: str
    section: str | None


def _label_kind(text: str, *, numbered: bool = False) -> str | None:
    """'blocking' / 'non-blocking' when text is a section label, else None."""
    if numbered or NOT_LABEL_RE.search(text):
        return None
    if LABEL_NONBLOCKING_RE.search(text):
        return "non-blocking"
    if LABEL_BLOCKING_RE.search(text):
        return "blocking"
    return None


def _head_lines(lines: list[str], start: int, end: int, *, skip_verdict: bool = False) -> str:
    """The starter line and the next 2 non-empty lines, all within lines[start:end]. With skip_verdict, verdict
    lines are passed over: the verdict line is not part of any finding, so a title heading followed by
    "**VERDICT: PASS WITH FINDINGS**" does not become a finding through the verdict's "FINDINGS"."""
    out = [lines[start]]
    for line in lines[start + 1:end]:
        if len(out) == 3:
            break
        if line.strip() and not (skip_verdict and VERDICT_STATEMENT_RE.match(line)):
            out.append(line)
    return "\n".join(out)


def split_findings(text: str) -> list[Finding]:
    lines = text.splitlines()
    n = len(lines)
    # Classify each line: ("h", level, heading text, label) | ("i", numbered) | ("b", label) | None.
    kinds: list[tuple | None] = []
    in_fence = False
    for line in lines:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            kinds.append(None)
            continue
        if in_fence:
            kinds.append(None)
            continue
        hm = HEADING_RE.match(line)
        if hm:
            htext = hm.group(2).strip()
            kinds.append(("h", len(hm.group(1)), htext,
                          _label_kind(htext, numbered=bool(NUMBERED_HEADING_RE.match(line)))))
            continue
        if ITEM_RE.match(line):
            kinds.append(("i", bool(NUMBERED_ITEM_RE.match(line))))
            continue
        bm = BOLD_ONLY_RE.match(line)
        if bm:
            lab = _label_kind(bm.group(1))
            kinds.append(("b", lab) if lab else None)
            continue
        kinds.append(None)

    def next_boundary(i: int, items: bool) -> int:
        """Index of the next heading or label line after i (and list item when items), else n."""
        for j in range(i + 1, n):
            k = kinds[j]
            if k is None:
                continue
            if k[0] in ("h", "b") or (items and k[0] == "i"):
                return j
        return n

    findings: list[Finding] = []
    # section: (kind, mode, level). A heading label's section ends at a heading of level <= its own. A bold
    # label's section ends at a heading of level <= the heading it sits under (level 0 when none) or at any
    # heading that is not itself a finding (a "### Checks" after a bold-labelled list closes the list).
    section: tuple[str, str, int] | None = None
    enclosing = 0
    in_finding_heading = False
    cur: tuple[int, str | None] | None = None   # (start line, section kind) of the open finding block

    def close(end: int) -> None:
        nonlocal cur
        if cur is not None:
            start, sk = cur
            findings.append(Finding(title=lines[start].strip(), body="\n".join(lines[start:end]).rstrip(),
                                    section=sk))
        cur = None

    for i, k in enumerate(kinds):
        if k is None:
            continue
        if k[0] == "h":
            close(i)
            _, level, htext, lab = k
            if lab:
                section = (lab, "h", level)
                enclosing = level
                in_finding_heading = False
                continue
            container = bool(CONTAINER_RE.match(htext.strip("*_ ")))
            window = _head_lines(lines, i, next_boundary(i, True), skip_verdict=True)
            is_f = not container and (bool(NUMBERED_HEADING_RE.match(lines[i])) or bool(MARKER_RE.search(window)))
            if section is not None:
                kind, mode, slevel = section
                if level <= slevel or (mode == "b" and not is_f):
                    section = None
            enclosing = level
            in_finding_heading = is_f
            if is_f:
                cur = (i, section[0] if section else None)
        elif k[0] == "b":
            close(i)
            section = (k[1], "b", enclosing)
            in_finding_heading = False
        elif k[0] == "i" and not in_finding_heading:
            close(i)
            sk = section[0] if section else None
            window = _head_lines(lines, i, next_boundary(i, True), skip_verdict=True)
            if sk is not None or k[1] or MARKER_RE.search(window):
                cur = (i, sk)
    close(n)
    return findings


# ---------------------------------------------------------------- blocking

def is_blocking(finding: Finding, verdict: str) -> bool:
    if verdict == "PASS":
        return False
    if finding.section == "non-blocking":
        return False
    if finding.section == "blocking":
        return True
    blines = finding.body.splitlines()
    head = _head_lines(blines, 0, len(blines)) if blines else ""
    head = CONFIDENCE_RE.sub(" ", head)
    return not NON_BLOCKING_RE.search(head)


# ---------------------------------------------------------------- locations and candidates

def parse_lines(s: str) -> list[tuple[int, int]]:
    """"107,134,166" -> [(107,107),(134,134),(166,166)]; "592-594" -> [(592,594)]. Unreadable parts are skipped."""
    out = []
    for part in s.split(","):
        m = RANGE_RE.match(part.strip())
        if not m:
            continue
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        out.append((min(a, b), max(a, b)))
    return out


def cited_locations(text: str) -> list[tuple[str, list[tuple[int, int]] | None]]:
    out = []
    for m in LOCATION_RE.finditer(text):
        path = m.group(1)
        while path.startswith("./"):
            path = path[2:]
        out.append((path, parse_lines(m.group(2)) if m.group(2) else None))
    return out


def path_matches(cited: str, answer_file: str) -> bool:
    return cited == answer_file or answer_file.endswith("/" + cited) or cited.endswith("/" + answer_file)


def _location_matches(path: str, lines: list[tuple[int, int]] | None, defect: dict) -> bool:
    if not path_matches(path, str(defect.get("file", ""))):
        return False
    if lines is None:
        return True
    # A defect whose lines cannot be read takes proposals on its file alone, like a file-only cite.
    ranges = parse_lines(str(defect.get("lines", "")))
    if not ranges:
        return True
    return any(a <= d + SLACK and b >= c - SLACK for a, b in lines for c, d in ranges)


def finding_matches(finding: Finding, defect: dict) -> bool:
    return any(_location_matches(p, ls, defect) for p, ls in cited_locations(finding.body))


@dataclass
class RunScore:
    run: Run
    verdict: str                  # ours (extract_verdict); verdict_right and false_fail come from it
    expected: str
    verdict_right: bool
    false_fail: bool
    defects_total: int
    # The blind scorer's reading. When the run is not yet scored, defects_found and scorer_verdict are None and
    # not_scored holds the reason.
    defects_found: int | None = None
    scorer_verdict: str | None = None                            # PASS, FAIL or UNKNOWN (the scorer's "none")
    scorer_found: dict[int, bool] = field(default_factory=dict)  # defect n (1-based) -> found
    scorer_where: dict[int, str] = field(default_factory=dict)   # defect n (1-based) -> the scorer's `where`
    blocking_outside_answer: list[OutsideFinding] = field(default_factory=list)
    scorer_notes: str = ""
    blind_id: str | None = None
    not_scored: str | None = NO_SCORES
    # File + line proposals (CANDIDATE_RULE): (defect n, 1-based like the scorer's n, finding title). Never counted.
    candidates: list[tuple[int, str]] = field(default_factory=list)
    unmatched_blocking: list[Finding] = field(default_factory=list)   # blocking findings proposed for no defect
    findings: list[Finding] = field(default_factory=list)

    @property
    def scored(self) -> bool:
        return self.not_scored is None

    @property
    def verdicts_agree(self) -> bool | None:
        """Whether the scorer's verdict equals ours; None when the run is not yet scored."""
        return None if not self.scored else self.scorer_verdict == self.verdict


def score_run(run: Run, answer: dict, scored: ScorerScore | str | None = None) -> RunScore:
    """run against its case's answer. scored is the run's ScorerScore, the reason it is not yet scored, or None
    (no --scores given). Verdict right and false FAIL use our verdict (VERDICT_SOURCE_RULE); defects found come
    only from the scorer (SCORER_RULE); candidates are computed for display only (CANDIDATE_RULE)."""
    verdict = extract_verdict(run.final_text)
    expected = str(answer.get("expected_verdict", "?"))
    defects = list(answer.get("defects") or [])
    findings = split_findings(run.final_text)
    blocking = [f for f in findings if is_blocking(f, verdict)]
    candidates: list[tuple[int, str]] = []
    used: set[int] = set()
    for n, defect in enumerate(defects, 1):
        for f in blocking:
            if finding_matches(f, defect):
                candidates.append((n, f.title))
                break
    for fi, f in enumerate(blocking):
        if any(finding_matches(f, d) for d in defects):
            used.add(fi)
    s = RunScore(
        run=run, verdict=verdict, expected=expected,
        verdict_right=verdict != "UNKNOWN" and verdict == expected,
        false_fail=verdict == "FAIL" and expected == "PASS",
        defects_total=len(defects), candidates=candidates,
        unmatched_blocking=[f for fi, f in enumerate(blocking) if fi not in used],
        findings=findings,
    )
    if isinstance(scored, ScorerScore):
        s.defects_found = scored.defects_found
        s.scorer_verdict = scored.verdict
        s.scorer_found = {d.n: d.found for d in scored.defects}
        s.scorer_where = {d.n: d.where for d in scored.defects}
        s.blocking_outside_answer = list(scored.blocking_outside_answer)
        s.scorer_notes = scored.notes
        s.blind_id = scored.blind_id
        s.not_scored = None
    elif isinstance(scored, str):
        s.not_scored = scored
    return s


# ---------------------------------------------------------------- per setup

@dataclass
class Spread:
    n: int
    mean: float
    stdev: float | None
    min: float
    max: float


def spread(values: list[float]) -> Spread:
    return Spread(n=len(values), mean=statistics.fmean(values),
                  stdev=statistics.stdev(values) if len(values) >= 2 else None,
                  min=min(values), max=max(values))


@dataclass
class SetupStats:
    fingerprint: str
    label: str
    n: int
    runs: list[RunScore]
    scored: int                    # runs the blind scorer has read; the defects-found figures use only these
    defects_found: Spread | None   # over scored runs; None when the setup has none scored
    false_fail: Spread             # over every run
    verdict_right: Spread          # over every run
    defects_found_sum: int         # over scored runs
    defects_total_sum: int         # over scored runs


def setup_label(run: Run) -> str:
    return f"{run.model} / {run.effort_label} / {run.fingerprint[:8]}"


def aggregate(scores: list[RunScore]) -> list[SetupStats]:
    """One SetupStats per fingerprint (agent file + model + effort), labelled from its first run by run id.
    Defects found (spread, sum and total) use only the runs the blind scorer has read; verdict right and false
    FAIL use every run."""
    groups: dict[str, list[RunScore]] = {}
    for s in sorted(scores, key=lambda s: s.run.run_id):
        groups.setdefault(s.run.fingerprint, []).append(s)
    out = []
    for fp, ss in groups.items():
        sc = [s for s in ss if s.scored]
        out.append(SetupStats(
            fingerprint=fp, label=setup_label(ss[0].run), n=len(ss), runs=ss, scored=len(sc),
            defects_found=spread([s.defects_found for s in sc]) if sc else None,
            false_fail=spread([int(s.false_fail) for s in ss]),
            verdict_right=spread([int(s.verdict_right) for s in ss]),
            defects_found_sum=sum(s.defects_found for s in sc),
            defects_total_sum=sum(s.defects_total for s in sc),
        ))
    return sorted(out, key=lambda st: st.label)
