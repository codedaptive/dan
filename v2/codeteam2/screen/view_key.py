"""view_key: the next key that walks a pane from a subagent's view back to its main conversation."""
from ._agent_rows import _agent_rows
from ._input_line import _input_line
from .constants import TASK_ROW_SELECTED
from .plain import plain


def view_key(ansi_screen: str) -> str | None:
    """The herdr key to send for the next step back to `main` through the agent list below the input box:
    "down" when no row is selected (the keyboard is in the box), "enter" when `main` is selected, "up" when any
    other row is; None when the list has no `main` row (no key is sent). That "down" enters the list on the
    shown row, "up" moves toward `main` at the top and "enter" shows main's view is read from Claude Code's agent
    list as captured in the test fixtures, not checked against a live session."""
    plains = [plain(x) for x in ansi_screen.splitlines()]
    start = _input_line(plains)
    rows = _agent_rows(plains, start) if start is not None else []
    if not any(m.group(2) == "main" for m in rows):
        return None
    selected = next((m.group(2) for m in rows if TASK_ROW_SELECTED.match(m.string)), None)
    if selected is None:
        return "down"
    return "enter" if selected == "main" else "up"
