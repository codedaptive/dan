"""The commands a test-runner's brief owes that its return gives no result for (team/claude/agents/test-runner.md:18-22).

Its one caller is return_fields_test_runner.py; it is a file of its own so each stays readable in one pass. Returns write
their receipts in many shapes (a heading per command, a numbered list, a table with one row per command or only the
differing argument), so a receipt is counted per section of the return rather than matched to the command's text."""
import re

_BRIEF_COMMAND = re.compile(r"make zone-(?:test-one|check)\b[^`\n]*")
_SPAN = re.compile(r"make zone-(?:test-one|check)\b[^`\n|]*")
_NEGATION = re.compile(r"\b(?:not|never|don't|do not)\b", re.I)
# A digit run followed by a space and a word ("702 passed", "5 passed") is a count, not an ordinal.
_ORDINAL = re.compile(r"[^\w\n]*(?:(?:command|run) +(\d+)\b|(\d+)(?:[.):](?!\d)| \|))", re.I)
_ANOTHER_ARGUMENT = re.compile(r"\s+(?:\S*=|-)")
# Sentence punctuation after a command; a `.` right after `=` or `/` is the argument's value (`DIR=.`), so it stays.
_TRAILING = re.compile(r"(?:[\s,;)]|(?<![=/])\.)+$")
_CLEAN = re.compile(r"\bclean\b", re.I)        # make zone-check's result
_TABLE_SEPARATOR = set("|-: ")
# Only a brief owing two to five commands is checked per command: with one, the return's result is its receipt.
_OWED_RANGE = range(2, 6)


def _normalised(line: str) -> str:
    return _TRAILING.sub("", " ".join(line.replace("`", "").replace("*", "").split()))


def _owed(brief: str) -> list[str]:
    # Each `make zone-test-one`/`make zone-check` in the brief, once, in brief order; a line that says not to run
    # it before naming it owes nothing.
    owed: list[str] = []
    for line in brief.splitlines():
        for match in _BRIEF_COMMAND.finditer(line):
            command = _normalised(match.group())
            if not _NEGATION.search(line[:match.start()]) and command not in owed:
                owed.append(command)
    return owed


def _section_start(line: str, owed: list[str]) -> tuple[bool, str | None]:
    # Whether `line` opens a section, and the owed command it is keyed to. A command span is keyed to the longest
    # owed command it starts with whose remainder does not begin with another argument, so a longer command is
    # never taken for a shorter one; a span with an argument the brief did not give is unkeyed, while prose after
    # the command ("DIR=a: PASS (see x=y)") keeps it keyed. An ordinal is keyed to that owed command.
    if span := _SPAN.search(line):
        text = _normalised(span.group())
        keys = [c for c in owed if text.startswith(c) and not _ANOTHER_ARGUMENT.match(text[len(c):])]
        return True, max(keys, key=len, default=None)
    if (ordinal := _ORDINAL.match(line)) and 1 <= int(ordinal.group(1) or ordinal.group(2)) <= len(owed):
        return True, owed[int(ordinal.group(1) or ordinal.group(2)) - 1]
    row = line.strip()
    return row.startswith("|") and not set(row) <= _TABLE_SEPARATOR, None


def unreceipted_commands(text: str, brief: str, result: re.Pattern[str]) -> list[str] | None:
    """The commands `brief` owes, in brief order, that `text` gives no receipt for; None unless the brief owes two to
    five distinct commands. A section of `text` starts at a line holding a command span, an ordinal from 1 to the
    owed count, or a markdown table row, and runs to the next start; one holding a `result` word or "clean" is a
    receipt. A keyed receipt covers its command, once; an unkeyed one covers some command. When receipts fall short,
    the last of the commands without a keyed receipt are the ones named, as many as are short."""
    owed = _owed(brief)
    if len(owed) not in _OWED_RANGE:
        return None
    sections: list[list] = []
    for line in text.splitlines():
        start, key = _section_start(line, owed)
        if start:
            sections.append([key, False])
        if sections and (result.search(line) or _CLEAN.search(line)):
            sections[-1][1] = True
    keyed = {key for key, receipt in sections if receipt and key}
    short = len(owed) - len(keyed) - sum(1 for key, receipt in sections if receipt and not key)
    lacking = [command for command in owed if command not in keyed]
    return lacking[len(lacking) - short:] if short > 0 else []
