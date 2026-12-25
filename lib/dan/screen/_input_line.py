"""_input_line: where the input box's ❯ line is (draft, _agent_rows)."""
from .constants import PROMPT, TASK_ROW_SELECTED


def _input_line(plains):
    """The index of the input box's ❯ line, or None: the last ❯ line that is not a selected row of the
    background-tasks list (that list has its own ❯ marker when it has the keyboard)."""
    for i in range(len(plains) - 1, -1, -1):
        if plains[i].lstrip().startswith(PROMPT) and not TASK_ROW_SELECTED.match(plains[i]):
            return i
    return None
