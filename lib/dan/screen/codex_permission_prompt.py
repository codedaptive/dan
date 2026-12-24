import re

from .plain import bare

QUESTION = "Would you like to run the following command?"
CHOICE = re.compile(r"(›)?\s*(\d+)\.\s+(.+)")


def codex_permission_prompt(text: str) -> dict | None:
    """Codex's run-command question: the No row's digit, the command and the selected row's digit; else None."""
    lines = [bare(line) for line in text.splitlines()]
    asked = [i for i, line in enumerate(lines) if line.startswith(QUESTION)]
    if not asked:
        return None
    after = lines[asked[-1] + 1:]
    rows = [match.groups() for match in map(CHOICE.fullmatch, after) if match]
    no = next((row for row in rows if row[2].startswith("No")), None)
    if no is None or not any(label.startswith("Yes") for _, _, label in rows):
        return None
    return {"no": no[1],
            "command": next((line[2:] for line in after if line.startswith("$ ")), None),
            "selected": next((digit for cursor, digit, _ in rows if cursor), None)}
