"""The fields a reviewing or running subagent's return lacks, by the shape its agent file asks for.

The designer's spec, Tatertot Stage 4 §4.3: a return without its fields is named to the lead at once, so it asks again
instead of acting on a guess. The count behind it (workcrews/cli/ledger/reports/tt4-return-fields-count.md) found
589 of 12,980 returns lacking fields. Six agents have a fixed return shape; every other agent gets []. Verdict
words are the uppercase words the agent files define, matched case-sensitively as whole words, so prose such as
"passed" or "green" never counts as a verdict."""
import re

RESULT = re.compile(r"\b(?:PASS|PASSED|FAIL|FAILED|UNFINISHED|BROKEN|REFUSED)\b")
COMMAND = re.compile(r"\b(?:make|zone-tool|zone-test|pytest|run\.sh|cargo|swift|npm|npx|xcodebuild|vitest|go test"
                     r"|py_compile|jj|git)\b|\bbash |\bsh -c")
BRIEF_COMMAND = re.compile(r"make zone-(?:test-one|check)\b[^`\n]*")
REVIEW_VERDICT = re.compile(r"\b(?:PASS|FAIL)\b")
REASONS_LINE = re.compile(r"^[^\w\n]*Reasons:", re.M)
PREFLIGHT_VERDICT = re.compile(r"\b(?:GREEN|AMBER|RED)\b")
COMMENT_VERDICT = re.compile(r"\b(?:PASS|FIXED|FAIL)\b")
GUARD_VERDICT = re.compile(r"(?:CLEAR|FINDINGS)\b")
LEAD_VERDICT = re.compile(r"\b(?:PASS|FAIL|GREEN|AMBER|RED|CLEAR|FINDINGS|BLOCKED|DONE|FIXED)\b")
COMMIT_LABEL = re.compile(r"\b(?:commit\w*|tips?|sha|head|changes?)\b", re.I)
HEX_ID = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
JJ_CHANGE_ID = re.compile(r"\b[k-z]{8,32}\b")
NO_COMMIT_REASON = re.compile(r"\b(?:no code|no commits?|nothing to commit|not committed|nothing was built"
                              r"|stopped|blocked)\b", re.I)
RED = re.compile(r"\bRED\b")


def _lacking(fields: list[tuple[str, bool]]) -> list[str]:
    return [name for name, present in fields if not present]


def _test_runner(text: str, brief: str) -> list[str]:
    # team/claude/agents/test-runner.md:22: per command, the command and PASS or FAIL.
    results = len(RESULT.findall(text))
    missing = _lacking([("a command", bool(COMMAND.search(text))), ("PASS or FAIL", results > 0)])
    commands = {" ".join(c.split()) for c in BRIEF_COMMAND.findall(brief)}
    if 0 < results < len(commands):
        missing.append(f"a result per command ({results} of {len(commands)})")
    return missing


def _change_reviewer(text: str, brief: str) -> list[str]:
    # team/claude/agents/change-reviewer.md:34 defers to skills/review-verdicts/SKILL.md:8-10 (PASS or FAIL)
    # and :60 (the verdict line is followed by a `Reasons:` line).
    return _lacking([("PASS or FAIL", bool(REVIEW_VERDICT.search(text))),
                     ("a Reasons: line", bool(REASONS_LINE.search(text)))])


def _preflight_checker(text: str, brief: str) -> list[str]:
    # team/claude/agents/preflight-checker.md:30: the verdict, GREEN, AMBER or RED.
    return _lacking([("GREEN, AMBER or RED", bool(PREFLIGHT_VERDICT.search(text)))])


def _comment_integrity(text: str, brief: str) -> list[str]:
    # team/claude/agents/comment-integrity.md:46-53: the verdict, PASS, FIXED or FAIL.
    return _lacking([("PASS, FIXED or FAIL", bool(COMMENT_VERDICT.search(text)))])


def _spec_guard_check(text: str, brief: str) -> list[str]:
    # team/claude/agents/spec-guard-check.md:36: first line CLEAR or FINDINGS; markdown decoration around it is
    # allowed, since agents bold or quote the verdict.
    first = next((line for line in text.splitlines() if line.strip()), "")
    return _lacking([("CLEAR or FINDINGS on the first line", bool(GUARD_VERDICT.match(first.strip("*#`>_- "))))])


def _has_commit(text: str) -> bool:
    labelled = [line for line in text.splitlines() if COMMIT_LABEL.search(line)]
    return (any(HEX_ID.search(line) or JJ_CHANGE_ID.search(line) for line in labelled)
            or bool(NO_COMMIT_REASON.search(text) or RED.search(text)))


def _request_lead(text: str, brief: str) -> list[str]:
    # team/claude/agents/request-lead.md:74: return once: the verdict, the receipts, the commits; the spec's
    # "or why none" is also accepted.
    return _lacking([("the commit, or why none", _has_commit(text)),
                     ("a verdict", bool(LEAD_VERDICT.search(text)))])


SHAPES = {
    "test-runner": _test_runner,
    "change-reviewer": _change_reviewer,
    "preflight-checker": _preflight_checker,
    "comment-integrity": _comment_integrity,
    "spec-guard-check": _spec_guard_check,
    "request-lead": _request_lead,
}


def return_fields_missing(agent: str, text: str, brief: str = "") -> list[str]:
    """The fields `agent`'s return `text` lacks, in the order its agent file lists them; [] for an agent with no
    fixed shape. `brief` is the prompt the agent was given: the test-runner owes one result per distinct
    `make zone-test-one` or `make zone-check` command in it."""
    shape = SHAPES.get(agent)
    return shape(text, brief) if shape else []
