"""The launch script's line that unsets an inherited task list, if the session gets none.

The launch script runs in a herdr pane's shell (scheduler/runtime_start.py types `bash <script>` there), and that shell may carry
a CLAUDE_CODE_TASK_LIST_ID inherited from whatever ran in the pane before. A session whose final env has no task
list (`[v2] status_lists` not the boolean true, staff given no list, or a `[v2.session_env]` overlay of "") must not
join that list, so its script unsets the variable. The caller (team/team_seat_env.py seat_env) adds the unset
right after PATH, as the script's last export.
"""
from collections.abc import Mapping


def task_list_unset(env: Mapping[str, str]) -> list[str]:
    """["unset CLAUDE_CODE_TASK_LIST_ID"] when `env` has no such key, else []. The caller branches on it: a
    non-empty list adds the variable as an unset export. A key present with "" keeps its exported value and is not
    unset."""
    return [] if "CLAUDE_CODE_TASK_LIST_ID" in env else ["unset CLAUDE_CODE_TASK_LIST_ID"]
