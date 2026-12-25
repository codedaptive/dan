"""_agent_rows: the input box's ❯ line and the rows of the agent list below the box (agent_view, view_key)."""
import re

from .constants import PROMPT, TASK_ROW_SELECTED

AGENT_ROW = re.compile(r"^\s*(?:❯\s*)?(?:└\s*)?([⏺◯])\s+(\S+)")


def _agent_rows(plains: list[str]) -> tuple[int | None, list[re.Match[str]]]:
    """(start, rows): the index of the input box's ❯ line, the last ❯ line that is not a selected row of the
    background-tasks list, and the AGENT_ROW matches (group 1 the marker, group 2 the name, .string the plain
    line) of the rows below the rule that closes the box; (None, []) when no input box is on screen."""
    start = next((i for i in range(len(plains) - 1, -1, -1)
                  if plains[i].lstrip().startswith(PROMPT) and not TASK_ROW_SELECTED.match(plains[i])), None)
    if start is None:
        return None, []
    rule = next((i for i in range(start + 1, len(plains))
                 if plains[i].strip().startswith("───") and len(plains[i].strip()) >= 10), len(plains))
    return start, [m for m in map(AGENT_ROW.match, plains[rule + 1:]) if m]
