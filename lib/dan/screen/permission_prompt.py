import re

from .constants import PROMPT
from .plain import bare
from .typed_text import typed_text

QUESTION = "Do you want to proceed?"
TITLES = ("Bash command", "Run command")
CHOICE = re.compile(r"(❯)?\s*(?:(\d+)\.\s+|(?=Yes|No))(.+)")


def _command(raw, lines, asked):
    titles = [i for i in range(asked) if lines[i].startswith(TITLES)]
    if not titles:
        return None
    for line in raw[titles[-1] + 1:asked]:
        command = typed_text(line).strip().strip("│").strip()
        if command:
            return command
    return None


def _choices(lines):
    rows = []
    for line in lines:
        match = CHOICE.fullmatch(line)
        if match:
            rows.append(match.groups())
        elif line.startswith(PROMPT):
            return []
    return rows


def permission_prompt(screen: str) -> dict | None:
    raw = screen.splitlines()
    lines = [bare(t) for t in raw]
    asked = [i for i, t in enumerate(lines) if t.startswith("Do you want to ")]
    if not asked:
        return None
    rows = _choices(lines[asked[-1] + 1:])
    no = next((row for row in rows if row[2].startswith("No")), None)
    if no is None or not any(label.startswith("Yes") for _, _, label in rows):
        return None
    return {"no": no[1], "command": _command(raw, lines, asked[-1]),
            "selected": next((digit or label for cursor, digit, label in rows if cursor), None)}
