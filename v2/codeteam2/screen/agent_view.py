"""agent_view: which agent's view a pane shows instead of the session's main conversation."""
import re

from ._by_intensity import _by_intensity
from ._input_line import _input_line
from ._is_rule import _is_rule
from .constants import PROMPT
from .plain import plain

# One row of the agent list below the input box: `  ⏺ main`, `  ◯ request-lead (+1)  Lead ...`, and a
# child row `  └ ◯ change-reviewer ...`. The rows not shown are greyed by colour, not by SGR 2, so the
# marker, not the intensity, says which agent's view the pane shows.
AGENT_ROW = re.compile(r"^\s*(?:❯\s*)?(?:└\s*)?([⏺◯])\s+(\S+)")
# The empty input box's faint placeholder in an agent's view.
VIEW_PLACEHOLDER = re.compile(r"^Message @(\S+?)…")


def agent_view(ansi_screen):
    """The name of the agent whose view the pane shows instead of the session's main conversation, or None
    when it shows the main conversation (or no input box is on screen).

    The agent list below the input box decides only when it has a `main` row: `main` marked ⏺ means the
    main conversation; `main` marked ◯ means the row marked ⏺ is the one shown. Otherwise (no list, no
    `main` row, or no row marked ⏺) the empty box's faint `Message @<name>…` placeholder decides. The
    same words at normal intensity are a person's draft, not a view."""
    lines = ansi_screen.splitlines()
    plains = [plain(x) for x in lines]
    start = _input_line(plains)
    if start is None:
        return None
    below = start + 1
    while below < len(plains) and not _is_rule(plains[below]):
        below += 1
    rows = [m for m in (AGENT_ROW.match(p) for p in plains[below + 1:]) if m]
    main = next((m.group(1) for m in rows if m.group(2) == "main"), None)
    if main == "⏺":
        return None
    if main == "◯":
        shown = [m.group(2) for m in rows if m.group(1) == "⏺"]
        if shown:
            return shown[0]
    normal, faint = _by_intensity(lines[start])
    normal = normal.replace("\xa0", " ").strip()
    if normal.startswith(PROMPT):
        normal = normal[len(PROMPT):].strip()
    if normal:
        return None             # a person's draft: not a view
    m = VIEW_PLACEHOLDER.match(faint.replace("\xa0", " ").strip())
    return m.group(1) if m else None
