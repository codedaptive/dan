from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def short(ref: str) -> str:
    """The parent part of a worktree folder name: develop/1.1.x -> develop."""
    return ref.split("/")[0]
