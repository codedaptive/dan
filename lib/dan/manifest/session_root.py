from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.model.team import Team


def session_root(team: Team, stem: str) -> str:
    root = team.get("worktree_root")
    if isinstance(root, str) and root.strip():
        return root
    return f"~/devlop/team-{stem}"
