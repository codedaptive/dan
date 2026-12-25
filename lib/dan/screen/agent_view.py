"""agent_view: which agent's view a pane shows instead of the session's main conversation."""
from ._agent_rows import _agent_rows
from ._input_line import _input_line
from .plain import plain


def agent_view(ansi_screen: str) -> str | None:
    """The name of the agent whose view the pane shows, or None when it shows the main conversation.

    Only the agent list below the input box decides: `main` marked ⏺ is the main conversation, and `main`
    marked ◯ means the first row marked ⏺ is the one shown. With no input box, no list, no `main` row or no
    row marked ⏺, the answer is None."""
    plains = [plain(x) for x in ansi_screen.splitlines()]
    start = _input_line(plains)
    if start is None:
        return None
    rows = _agent_rows(plains, start)
    main = next((m.group(1) for m in rows if m.group(2) == "main"), None)
    if main != "◯":
        return None
    return next((m.group(2) for m in rows if m.group(1) == "⏺"), None)
