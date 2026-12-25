"""draft: the unsent text in a session's input box."""
from ._input_line import _input_line
from ._is_rule import _is_rule
from .constants import PROMPT
from .plain import plain
from .typed_text import typed_text


def draft(ansi_screen):
    """Any unsent text in the session's input box, its wrapped lines joined with spaces, or "" when the box is
    empty (or shows only Claude Code's faint suggestion), or None when no input box is on screen. Read for
    a seat still in a herdr pane, whose mail waits while a person has unsent text there."""
    lines = ansi_screen.splitlines()
    plains = [plain(x) for x in lines]
    start = _input_line(plains)
    if start is None:
        return None
    parts = []
    for j in range(start, len(lines)):
        if j > start and _is_rule(plains[j]):
            break
        text = typed_text(lines[j])
        if j == start:
            text = text.lstrip()
            text = text[len(PROMPT):] if text.startswith(PROMPT) else text
        parts.append(text.replace("\xa0", " "))
    return " ".join(p.strip() for p in parts if p.strip())
