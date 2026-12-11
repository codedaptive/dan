"""_agent_rows: the rows of the agent list below the input box (agent_view, view_key)."""
import re

from ._is_rule import _is_rule

# One row of the agent list below the input box: `  ⏺ main`, `  ◯ request-lead (+1)  Lead ...`, and a
# child row `  └ ◯ change-reviewer ...`. The rows not shown are greyed by colour, not by SGR 2, so the
# marker, not the intensity, says which agent's view the pane shows.
AGENT_ROW = re.compile(r"^\s*(?:❯\s*)?(?:└\s*)?([⏺◯])\s+(\S+)")


def _agent_rows(plains, start):
    """The AGENT_ROW matches (group 1 the marker, group 2 the name, .string the plain line) of the rows below
    the rule that closes the input box whose ❯ line is plains[start]."""
    below = start + 1
    while below < len(plains) and not _is_rule(plains[below]):
        below += 1
    return [m for m in (AGENT_ROW.match(p) for p in plains[below + 1:]) if m]
