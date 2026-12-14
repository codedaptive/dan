"""permission_prompt: does a screen show Claude Code's live "Do you want to proceed?" question, and how to say No
(SPEC-permission-prompt-2026-11-30, section 1)."""
import re

from .constants import PROMPT
from .plain import plain
from .typed_text import typed_text

QUESTION = "Do you want to proceed?"
# Matched as prefixes: "Bash command" also covers "Bash command (…)" (Claude Code's template adds a suffix such
# as "unsandboxed"); "Run command" is the fitted title.
TITLES = ("Bash command", "Run command")
CHOICE = re.compile(r"(?:❯\s*)?(\d+)\.\s+(.*)")


def _bare(line: str) -> str:
    """The line with its escapes, box borders (│) and surrounding spaces removed."""
    return plain(line).strip().strip("│").strip()


def permission_prompt(screen: str) -> dict | None:
    """{"no": the digit of the row labelled No, "command": the first line of the command the dialog shows, or
    None}, or None when no live question shows. Live: the last line that is exactly the question has numbered
    choice rows below it, among them a Yes row and a row whose label starts "No", and no input box line (a ❯ line
    that is not a choice row) below it; a question quoted above an input box is not live. The dialog draws no
    input box, so draft would read its "❯ 1. Yes" row as unsent text.
    The command is read as Claude Code's Bash permission dialog lays it out (Claude Code 2.1.328's component,
    read from its installed bundle and modelled in the test fixtures, not captured live): a title ("Bash
    command" or "Bash command (…)", where Claude Code's template adds a suffix such as "unsandboxed", or "Run
    command" when fitted), the description in faint text, the command at normal intensity,
    the reason, then the question. Below the last title line above the question, the first line with any
    normal-intensity text (typed_text, which drops the faint description) is the command's first line. A dialog
    with no such title (another tool's permission) has command None."""
    lines = [_bare(t) for t in screen.splitlines()]
    asked = [i for i, t in enumerate(lines) if t == QUESTION]
    if not asked:
        return None
    below = lines[asked[-1] + 1:]
    if any(t.startswith(PROMPT) and not CHOICE.fullmatch(t) for t in below):
        return None
    rows = [m.groups() for m in map(CHOICE.fullmatch, below) if m]
    no = next((digit for digit, label in rows if label.startswith("No")), None)
    if no is None or not any(label.startswith("Yes") for _, label in rows):
        return None
    raw = screen.splitlines()
    titles = [i for i in range(asked[-1]) if lines[i].startswith(TITLES)]
    body = [typed_text(t).strip().strip("│").strip() for t in raw[titles[-1] + 1:asked[-1]]] if titles else []
    return {"no": no, "command": next((t for t in body if t), None)}
