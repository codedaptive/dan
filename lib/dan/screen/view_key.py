"""view_key: the next key that walks a pane from a subagent's view back to its main conversation."""
from ._agent_rows import _agent_rows
from .constants import TASK_ROW_SELECTED
from .plain import plain


def view_key(screen: str) -> str | None:
    """The key to send for the next step back to `main` through the agent list below the input box:
    "down" when no row is selected (the keyboard is in the box), "enter" when `main` is selected, "up" when any
    other row is; None when the list has no `main` row (no key is sent). Checked live (v2/RESULTS.md, "Agent
    view walk-back keys"): "up" moves the selection one row toward `main`, and "enter" on `main` shows main's
    view. While the footer shows a pill, the first "down" from the box selects that pill; no reader sees the
    selected pill, so this says "down" again, and that "down" enters the list at `main`, its top row. "down"
    with no pill showing is not checked live."""
    _, rows = _agent_rows([plain(x) for x in screen.splitlines()])
    if not any(m.group(2) == "main" for m in rows):
        return None
    selected = next((m.group(2) for m in rows if TASK_ROW_SELECTED.match(m.string)), None)
    if selected is None:
        return "down"
    return "enter" if selected == "main" else "up"
