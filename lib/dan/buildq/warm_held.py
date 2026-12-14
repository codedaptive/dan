from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.files import Files


def warm_held(files: Files, path) -> bool:
    """Probe without creating or rewriting the worktree's warm lock."""
    if not path:
        return False
    try:
        lock = files.lock(path, create=False, timeout=0)
    except OSError:
        return False
    if lock is None:
        return True
    files.unlock(lock)
    return False
