from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def gone_workspace(tree: Path) -> bool:
    """Whether tree is a folder whose request work tree is gone: a real directory (not a symlink) with no .git entry,
    so git cannot remove it."""
    return tree.is_dir() and not tree.is_symlink() and not host.os.path.lexists(tree / ".git")
