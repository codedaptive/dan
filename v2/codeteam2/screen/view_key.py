"""view_key: the next key that walks a pane from a subagent's view back to its main conversation."""
from ._input_line import _input_line
from ._is_rule import _is_rule
from .agent_view import AGENT_ROW
from .constants import TASK_ROW_SELECTED
from .plain import plain


def view_key(ansi_screen: str) -> str | None:
    """The herdr key for the next step back to `main` through the agent list below the input box, or None
    when that list has no `main` row (there is nothing to walk to). With the keyboard in the box (no row
    selected) "down" moves it into the list; on `main` "enter" shows main's view; on any other row "up" moves
    toward `main`, the list's top row."""
    plains = [plain(x) for x in ansi_screen.splitlines()]
    start = _input_line(plains)
    if start is None:
        return None
    below = start + 1
    while below < len(plains) and not _is_rule(plains[below]):
        below += 1
    rows = [(m.group(2), TASK_ROW_SELECTED.match(p)) for p in plains[below + 1:] if (m := AGENT_ROW.match(p))]
    if not any(name == "main" for name, _ in rows):
        return None
    selected = next((name for name, sel in rows if sel), None)
    if selected is None:
        return "down"
    return "enter" if selected == "main" else "up"
