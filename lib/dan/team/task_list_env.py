"""The task list variable a session's launch script exports, if any.

Claude Code shares one task list among the sessions started with the same CLAUDE_CODE_TASK_LIST_ID.
The designers get the product's milestone list and each lane's coordinator its lane's list (Bob's status-lists
objective, 2026-11-18, item 5; moot plan fact cf304c0e); the orchestrator gets its own list, <product>-orc, so it
shares none with the designers; other staff (Kong, Nagatha) get none.
"""
from collections.abc import Mapping
from typing import Any, Protocol


def milestones_list_id(product: str) -> str:
    """The CLAUDE_CODE_TASK_LIST_ID of `product`'s milestone list: the designers' list."""
    return f"{product}-milestones"


class _Team(Protocol):
    """The assistant roles used for assigning milestone lists."""
    @property
    def assistants(self) -> Mapping[str, Mapping[str, Any]]: ...


def task_list_env(cfg: Mapping[str, Any], product: str, key: str, kind: str, t: _Team) -> dict[str, str]:
    """The session's CLAUDE_CODE_TASK_LIST_ID, or {} when it gets none. Unless `[v2] status_lists` is the
    boolean true it returns {} before reading `t`."""
    if cfg.get("status_lists") is not True:
        return {}
    if key == "orc":
        return {"CLAUDE_CODE_TASK_LIST_ID": f"{product}-orc"}
    if str(t.assistants.get(key, {}).get("role", "")).lower() == "designer":
        return {"CLAUDE_CODE_TASK_LIST_ID": milestones_list_id(product)}
    if kind == "lane":
        return {"CLAUDE_CODE_TASK_LIST_ID": f"{product}-{key}"}
    return {}
