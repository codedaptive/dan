"""The commands a test-runner's brief owes that its return gives no result for (team/claude/agents/test-runner.md:18-22).

Its one caller is return_fields_missing.py; it is a file of its own so each stays readable in one pass."""
import re

_BRIEF_COMMAND = re.compile(r"make zone-(?:test-one|check)\b[^`\n]*")
_NEGATION = re.compile(r"\b(?:not|never|don't|do not)\b", re.I)
# Only a brief owing two to five commands is checked per command: with one, the return's result is its receipt.
_OWED_RANGE = range(2, 6)


def _normalised(line: str) -> str:
    return " ".join(line.replace("`", "").replace("*", "").split()).rstrip(".,;) ")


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


def unreceipted_commands(text: str, brief: str, result: re.Pattern[str]) -> list[str]:
    """The commands `brief` owes, in brief order, that no section of `text` gives a `result` word for; [] unless the
    brief owes two to five distinct commands. A line of `text` naming an owed command (the longest it contains, so a
    short command is not taken for a longer one that extends it) opens that command's section, which runs to the next
    naming line; a result word in any of its sections is its receipt."""
    owed = _owed(brief)
    if len(owed) not in _OWED_RANGE:
        return []
    received, current = set(), None
    for line in map(_normalised, text.splitlines()):
        current = max((c for c in owed if c in line), key=len, default=current)
        if current and result.search(line):
            received.add(current)
    return [command for command in owed if command not in received]
