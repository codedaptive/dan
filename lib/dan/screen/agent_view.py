"""agent_view: which agent's view a pane shows instead of the session's main conversation."""
import re

from ._agent_rows import _agent_rows
from .constants import PROMPT
from .plain import plain

VIEW_PLACEHOLDER = re.compile(r"Message @([^\s…]+)…")


def agent_view(screen: str) -> str | None:
    """The name of the agent whose view the pane shows instead of the session's main conversation, or None
    when it shows the main conversation (or no input box is on screen).

    The agent list below the input box decides only when it has a `main` row: `main` marked ⏺ means the
    main conversation; `main` marked ◯ means the row marked ⏺ is the one shown. Otherwise (no list, no
    `main` row, or no row marked ⏺) the box's text decides: exactly `Message @<name>…` names the agent,
    and any other text, or none, is not a view."""
    plains = [plain(x) for x in screen.splitlines()]
    start, rows = _agent_rows(plains)
    if start is None:
        return None
    main = next((m.group(1) for m in rows if m.group(2) == "main"), None)
    if main == "⏺":
        return None
    shown = next((m.group(2) for m in rows if m.group(1) == "⏺"), None)
    if main and shown:
        return shown
    placeholder = VIEW_PLACEHOLDER.fullmatch(plains[start].lstrip()[len(PROMPT):].replace("\xa0", " ").strip())
    return placeholder.group(1) if placeholder else None
