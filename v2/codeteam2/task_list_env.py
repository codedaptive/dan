"""The task list variable a session's launch script exports, if any.

Claude Code shares one task list among the sessions started with the same CLAUDE_CODE_TASK_LIST_ID.
The designers get the product's milestone list and each lane's coordinator its lane's list (Bob's status-lists
objective, 2026-11-18, item 5; moot plan fact cf304c0e); the orchestrator gets its own list, <product>-orc, so it
shares none with the designers; other staff (Kong, Nagatha) get none.
"""
from collections.abc import Mapping
from typing import Any, Protocol

from .milestones_list_id import milestones_list_id


class _Team(Protocol):
    """What this function reads of v1's Team (bin/codeteam's `assistants`). A Protocol because v1 is
    bin/codeteam loaded at runtime (team/load_v1.py), so `v1.Team` cannot be imported for typing.
    """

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
