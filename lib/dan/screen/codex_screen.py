"""The scheduler's Screen implementation for a Codex seat (codex-cli 0.179.0 layouts).

Only the live bottom of a screen counts, so an approval prompt or input box left in the scrollback is not read."""
import re

from ._is_rule import _is_rule
from .plain import bare, plain

QUESTION = "Would you like to run the following command?"
CURSOR = "›"
_APPROVAL_FOOTER = "Press enter to confirm or esc to cancel"
_TRUST_TITLE = "Hooks need review"
_TRUST_FOOTER = "enter confirm · esc skip"
_EMPTY_BOX = "› Ask Codex to do anything"
_BUSY = re.compile(r"\(\d[^()]*esc to interrupt\)")
_FOOTER_LINES = 3
_CHOICE = re.compile(r"(?:›\s*)?(\d+)\.\s+(.*)")

__all__ = ("CURSOR", "QUESTION", "agent_view", "composer_ready", "exit_dialog", "known", "permission_prompt",
           "plain", "retry_line", "task_list_focused", "trust_prompt", "view_key")


def known(screen: str) -> bool:
    """True for the approval prompt and for the empty input box, which idle, working and reconnecting screens show."""
    return permission_prompt(screen) is not None or _empty_box(_lines(screen))


def composer_ready(screen: str) -> bool:
    """True when the focused, empty input box is drawn and no working or reconnecting status line shows."""
    lines = _lines(screen)
    return _empty_box(lines) and not any(map(_BUSY.search, lines))


def permission_prompt(screen: str) -> dict | None:
    """{"no": the digit of the row labelled No, "command": the command the prompt shows, or None}, or None when no
    live approval prompt shows."""
    lines = _lines(screen)
    if not lines or lines[-1] != _APPROVAL_FOOTER or QUESTION not in lines:
        return None
    body = lines[max(i for i, t in enumerate(lines) if t == QUESTION) + 1:-1]
    rows = [_CHOICE.fullmatch(t) for t in body]
    first = next((i for i in reversed(range(len(rows)))
                  if rows[i] and rows[i][1] == "1" and rows[i][2].startswith("Yes")), None)
    if first is None:
        return None
    no = next((m[1] for m in rows[first:] if m and m[2].startswith("No")), None)
    if no is None:
        return None
    return {"no": no, "command": _command(body[:first])}


def trust_prompt(screen: str) -> bool:
    """True when Codex's live hook-trust prompt shows."""
    lines = _lines(screen)
    return bool(lines) and lines[-1] == _TRUST_FOOTER and _TRUST_TITLE in lines


def exit_dialog(screen: str) -> bool:
    return False


def agent_view(screen: str) -> str | None:
    return None


def task_list_focused(screen: str) -> bool:
    return False


def view_key(screen: str) -> str | None:
    return None


def retry_line(screen: str) -> str | None:
    return None


def _lines(screen: str) -> list[str]:
    return [t for t in map(bare, screen.splitlines()) if t]


def _empty_box(lines: list[str]) -> bool:
    return any(lines[i] == _EMPTY_BOX and _is_rule(lines[i - 1]) and _is_rule(lines[i + 1])
               for i in range(max(len(lines) - _FOOTER_LINES - 2, 1), len(lines) - 1))


def _command(above_choices: list[str]) -> str | None:
    start = next((i for i, t in enumerate(above_choices) if t.startswith("$ ")), None)
    if start is None:
        return None
    return " | ".join([above_choices[start].removeprefix("$ "), *above_choices[start + 1:]])
