"""exit_dialog: does a screen show Claude's live "Background work is running" question after an /exit."""
import re

from .plain import plain

_TITLE = "Background work is running"
_CHOICE = re.compile(r"(?:❯\s*)?\d\. (?:Exit and stop tasks|Move to background and exit)")


def _bare(line: str) -> str:
    """The line with its escapes, box borders (│) and surrounding spaces removed."""
    return plain(line).strip().strip("│").strip()


def exit_dialog(screen: str) -> bool:
    """True only when the dialog is live at the bottom of the screen: a footer line with "Esc to cancel"
    among the last three non-blank lines, above it a line that is exactly the title, and between the two a
    choice row ("❯ 1. Exit and stop tasks", "2. Move to background and exit"). Matching the phrases anywhere
    would take a conversation or document quoting them for the dialog, and send it keys."""
    lines = [t for t in map(_bare, screen.splitlines()) if t]
    footers = [i for i in range(max(len(lines) - 3, 0), len(lines)) if "Esc to cancel" in lines[i]]
    if not footers:
        return False
    titles = [j for j in range(footers[-1]) if lines[j] == _TITLE]
    return bool(titles) and any(_CHOICE.fullmatch(t) for t in lines[titles[-1] + 1:footers[-1]])
