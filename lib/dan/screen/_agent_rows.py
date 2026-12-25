"""_agent_rows: the rows of the agent list below the input box (agent_view, view_key)."""
import re

from ._input_line import _input_line
from ._is_rule import _is_rule

AGENT_ROW = re.compile(r"^\s*(?:❯\s*)?(?:└\s*)?([⏺◯])\s+(\S+)")


def _agent_rows(plains: list[str]) -> list[re.Match[str]]:
    """The AGENT_ROW matches (group 1 the marker, group 2 the name, .string the plain line) of the rows below the
    rule that closes the input box; none when no input box is on screen."""
    start = _input_line(plains)
    if start is None:
        return []
    rule = next((i for i in range(start + 1, len(plains)) if _is_rule(plains[i])), len(plains))
    return [m for m in map(AGENT_ROW.match, plains[rule + 1:]) if m]
