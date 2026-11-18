"""Which Claude Code task list a session's launch script names, if any.

Claude Code shares one task list among the sessions started with the same CLAUDE_CODE_TASK_LIST_ID.
Bob's status-lists objective (~/dev_docs/forge-design/15-OBJECTIVE-status-lists.md, item 5) gives the
orchestrator and the designers the product's milestone list, each lane's coordinator its lane's list,
and other staff (Kong, Nagatha) none.
"""


def task_list_id(on: bool, product: str, key: str, kind: str, role: str) -> str | None:
    """The task list id for a session, or None when it gets none (or `[v2] status_lists` is off)."""
    if not on:
        return None
    if key == "orc" or role.lower() == "designer":
        return f"{product}-milestones"
    if kind == "lane":
        return f"{product}-{key}"
    return None
