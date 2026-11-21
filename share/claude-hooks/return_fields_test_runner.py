"""The fields a test-runner's return lacks (spec Tatertot Stage 4 §4.3's row; team/claude/agents/test-runner.md:18-22).

Its one caller is return_fields_missing.py; it is a file of its own so each stays readable in one pass. The fields, in
order: "a command", "PASS or FAIL", "the counts", "the receipt path", then a result per command the brief owes
(return_fields_sections.py). Counts and the receipt path are checked over the whole return, not per command.

The result word is PASS or FAIL as the agent file says, and also PASSED and FAILED (pytest's words), UNFINISHED
(test-runner.md:26), and BROKEN and REFUSED (team/claude/skills/zone-tests/SKILL.md, the test tool's words), matched
case-sensitively as whole words, so prose such as "passed" never counts as one.

A command is a word that only names a tool (any `zone-` word, pytest, run.sh, ...), or a word that is also English
(make, git, go, ...) only in a command's form: first in a backtick span, or followed by an option, a path, an
assignment or a `zone-` target, so "make sure" or "make: PASS" is not one. When the brief owes two to five commands,
the result per command takes the place of "a command".

Counts are a number with a test runner's count word ("3 passed", "Ran 22", "6 / 0 / 0", "passed: 28"); a "counts"
label without a number is not one. The receipt path is a `.test-record-<hex>.json` path or the word record or
receipt, since a cached answer often names its record without printing the path."""
import re

from return_fields_sections import unreceipted_commands

_RESULT = re.compile(r"\b(?:PASS|PASSED|FAIL|FAILED|UNFINISHED|BROKEN|REFUSED)\b")
_PROSE_TOOL = r"(?:make|git|swift|cargo|npm|jj|bash|sh|go)(?![\w-])"
_COMMAND = re.compile(r"(?<![\w.-])(?:zone-[\w-]+|pytest|run\.sh|py_compile|xcodebuild|vitest|npx)(?![\w-])"
                      rf"|`{_PROSE_TOOL}|(?<![\w.-]){_PROSE_TOOL} +(?:-|zone-|[^\s/=]*[/=])")
_COUNTS = re.compile(r"\b\d+\s+(?:passed|failed|tests?|ok|errors?|skipped|ignored|run|ran|selected|deselected"
                     r"|filtered|succeeded|executed|cases?|checks?)\b|\b(?:ran|executed)\s+\d+|\b\d+\s+of\s+\d+\b"
                     r"|\b\d+\s*/\s*\d+\s*/\s*\d+\b|\b(?:passed|failed|counts?)\s*[:=]?\s*\d+", re.I)
_RECEIPT = re.compile(r"\.test-record-[0-9a-f]+\.json|\b(?:records?|receipts?)\b", re.I)


def runner_fields_missing(text: str, brief: str) -> list[str]:
    """The test-runner fields `text` lacks, in the order above, for a return to `brief`. The results per owed command
    are asked only of a return that has a result at all."""
    unreceipted = unreceipted_commands(text, brief, _RESULT)
    has_result = bool(_RESULT.search(text))
    fields = [("a command", unreceipted is not None or bool(_COMMAND.search(text))),
              ("PASS or FAIL", has_result),
              ("the counts", bool(_COUNTS.search(text))),
              ("the receipt path", bool(_RECEIPT.search(text)))]
    missing = [name for name, present in fields if not present]
    if has_result and unreceipted:
        missing += [f"a result for {command}" for command in unreceipted]
    return missing
