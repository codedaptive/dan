"""task_list_focused: whether the keyboard is in the background-tasks list."""
from .constants import TASK_ROW_SELECTED
from .plain import plain


def task_list_focused(ansi_screen):
    """True when the keyboard is in the background-tasks list below the input box, not in the box."""
    return any(TASK_ROW_SELECTED.match(plain(x)) for x in ansi_screen.splitlines())
