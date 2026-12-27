from __future__ import annotations

from pathlib import Path


def worktree_team(worktree: str | Path | None) -> str | None:
    return next((part for part in Path(worktree or "").parts if part.startswith("team-")), None)
