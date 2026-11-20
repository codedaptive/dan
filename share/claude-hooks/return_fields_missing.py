"""The fields a reviewing or running subagent's return lacks, by the shape its agent file asks for.

The designer's spec, Tatertot Stage 4 §4.3: a return without its fields is named to the lead at once, so it asks again
instead of acting on a guess. The count behind it (workcrews/cli/ledger/reports/tt4-return-fields-count.md) found
589 of 12,980 returns lacking fields. Six agents have a fixed return shape; every other agent gets []. The fields
checked are the rows of the spec's §4.3 table, and each agent file gives their exact form (§4.3: "the lane takes the
exact shape from each agent's own file"), so the other items a return carries (counts, the receipt path) are not
checked, except the test-runner's result per command its brief owes (team/claude/agents/test-runner.md:18-22).

Verdict words are the uppercase words the agent files define, matched case-sensitively as whole words, so prose such
as "passed" or "green" never counts as a verdict. Besides its file's PASS and FAIL, the test-runner's result also
accepts PASSED and FAILED (pytest's words), UNFINISHED (team/claude/agents/test-runner.md:26), and BROKEN and REFUSED
(team/claude/skills/zone-tests/SKILL.md, the test tool's words); the request-lead's verdict also accepts BLOCKED,
the word team/claude/rules/global.md rule 7 gives for work that cannot go on.

A test-runner's command is a word that only names a tool (any `zone-` word, pytest, run.sh, ...), or a word that is
also English (make, git, go, ...) only in a command's form: first in a backtick span, or followed by an option, a
path, an assignment or a `zone-` target, so "make sure" or "make: PASS" is not one. When the brief owes two to five
commands, a receipt per command (return_fields_sections.py) takes the place of "a command"."""
import re

from return_fields_sections import unreceipted_commands

_RESULT = re.compile(r"\b(?:PASS|PASSED|FAIL|FAILED|UNFINISHED|BROKEN|REFUSED)\b")
_PROSE_TOOL = r"(?:make|git|swift|cargo|npm|jj|bash|sh|go)(?![\w-])"
_COMMAND = re.compile(r"(?<![\w.-])(?:zone-[\w-]+|pytest|run\.sh|py_compile|xcodebuild|vitest|npx)(?![\w-])"
                      rf"|`{_PROSE_TOOL}|(?<![\w.-]){_PROSE_TOOL} +(?:-|zone-|[^\s/=]*[/=])")
_REVIEW_VERDICT = re.compile(r"\b(?:PASS|FAIL)\b")
_REASONS_LINE = re.compile(r"^[^\w\n]*Reasons[*_`]*:", re.M)
_PREFLIGHT_VERDICT = re.compile(r"\b(?:GREEN|AMBER|RED)\b")
_COMMENT_VERDICT = re.compile(r"\b(?:PASS|FIXED|FAIL)\b")
_GUARD_VERDICT = re.compile(r"(?:CLEAR|FINDINGS)\b")
_LEAD_VERDICT = re.compile(r"\b(?:PASS|FAIL|GREEN|AMBER|RED|CLEAR|FINDINGS|BLOCKED|DONE|FIXED)\b")
_COMMIT_LABEL = re.compile(r"\b(?:commit\w*|tips?|sha|head|changes?)\b", re.I)
_HEX_ID = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
_JJ_CHANGE_ID = re.compile(r"`[k-z]{8,32}`")
_NO_COMMIT_REASON = re.compile(r"\b(?:no code|no commits?|nothing to commit|not committed|nothing was built"
                               r"|stopped|blocked)\b", re.I)
_RED = re.compile(r"\bRED\b")


def _lacking(fields: list[tuple[str, bool]]) -> list[str]:
    return [name for name, present in fields if not present]


def _test_runner(text: str, brief: str) -> list[str]:
    # team/claude/agents/test-runner.md:18-22: per command, the command and PASS or FAIL. When the brief owes
    # commands to check one by one, a result for each replaces "a command", and is asked only of a return that has a
    # result at all.
    unreceipted = unreceipted_commands(text, brief, _RESULT)
    has_result = bool(_RESULT.search(text))
    missing = _lacking([("a command", unreceipted is not None or bool(_COMMAND.search(text))),
                        ("PASS or FAIL", has_result)])
    if has_result and unreceipted:
        missing += [f"a result for {command}" for command in unreceipted]
    return missing


def _change_reviewer(text: str, brief: str) -> list[str]:
    # team/claude/agents/change-reviewer.md:34 defers to skills/review-verdicts/SKILL.md:8-10 (PASS or FAIL)
    # and :60 (the verdict line is followed by a `Reasons:` line, which agents often bold or list).
    return _lacking([("PASS or FAIL", bool(_REVIEW_VERDICT.search(text))),
                     ("a Reasons: line", bool(_REASONS_LINE.search(text)))])


def _preflight_checker(text: str, brief: str) -> list[str]:
    # team/claude/agents/preflight-checker.md:4 names the verdicts GREEN, AMBER or RED; :30 returns "the verdict".
    return _lacking([("GREEN, AMBER or RED", bool(_PREFLIGHT_VERDICT.search(text)))])


def _comment_integrity(text: str, brief: str) -> list[str]:
    # team/claude/agents/comment-integrity.md:46-53: the verdict, PASS, FIXED or FAIL.
    return _lacking([("PASS, FIXED or FAIL", bool(_COMMENT_VERDICT.search(text)))])


def _spec_guard_check(text: str, brief: str) -> list[str]:
    # team/claude/agents/spec-guard-check.md:36: first line CLEAR or FINDINGS; markdown decoration around it is
    # allowed, since agents bold or quote the verdict.
    first = next((line for line in text.splitlines() if line.strip()), "")
    return _lacking([("CLEAR or FINDINGS on the first line", bool(_GUARD_VERDICT.match(first.strip("*#`>_- "))))])


def _commit_lines(text: str) -> list[str]:
    # Each label line and the block under it: the following lines up to the first blank line after a non-blank one.
    found, block = [], "out"
    for line in text.splitlines():
        if _COMMIT_LABEL.search(line):
            found.append(line)
            block = "opened"
        elif not line.strip():
            block = "out" if block == "in" else block
        elif block != "out":
            found.append(line)
            block = "in"
    return found


def _has_commit(text: str) -> bool:
    # A commit id counts only on or under a line that labels it, so a stray hex word elsewhere is not taken for one;
    # a jj change id only in backticks, since a k-z word of eight letters is often English. A reason for no commit
    # is accepted anywhere in the text, since a lead writes it in prose, not on a labelled line: the field is a floor
    # that catches a return with neither, not a proof that a commit exists.
    return (any(_HEX_ID.search(line) or _JJ_CHANGE_ID.search(line) for line in _commit_lines(text))
            or bool(_NO_COMMIT_REASON.search(text) or _RED.search(text)))


def _request_lead(text: str, brief: str) -> list[str]:
    # team/claude/agents/request-lead.md:74: return once, verdict first: the verdict, the receipts, the commits;
    # the spec's "or why none" is also accepted.
    return _lacking([("a verdict", bool(_LEAD_VERDICT.search(text))),
                     ("the commit, or why none", _has_commit(text))])


_SHAPES = {
    "test-runner": _test_runner,
    "change-reviewer": _change_reviewer,
    "preflight-checker": _preflight_checker,
    "comment-integrity": _comment_integrity,
    "spec-guard-check": _spec_guard_check,
    "request-lead": _request_lead,
}


def return_fields_missing(agent: str, text: str, brief: str = "") -> list[str]:
    """The fields `agent`'s return `text` lacks, in the order its agent file lists them; [] for an agent with no
    fixed shape. `brief` is the prompt the agent was given: when the return has a result and the brief owes two to
    five distinct `make zone-test-one` or `make zone-check` commands (none on a line that says not to run it), "a
    command" is not asked and each owed command short of a receipt is named "a result for <command>"."""
    shape = _SHAPES.get(agent)
    return shape(text, brief) if shape else []
