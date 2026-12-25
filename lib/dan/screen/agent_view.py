"""agent_view: which agent's view a pane shows instead of the session's main conversation."""
from ._agent_rows import _agent_rows
from .plain import plain


def agent_view(screen: str) -> str | None:
    """The name of the agent whose view the pane shows instead of the session's main conversation, or None
    when it shows the main conversation.

    The agent list below the input box alone decides: `main` marked ◯ means the row marked ⏺ is the one shown.
    With `main` marked ⏺, no list, no `main` row or no row marked ⏺, it is the main conversation. The input box's
    own text never decides, since a person can type what an agent's view shows there."""
    rows = [m.groups() for m in _agent_rows([plain(x) for x in screen.splitlines()])]
    shown = next((name for marker, name in rows if marker == "⏺"), None)
    return shown if ("◯", "main") in rows and shown != "main" else None
