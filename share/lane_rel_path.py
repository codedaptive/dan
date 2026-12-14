"""lane_rel_path: one spelling for a path a test key or a run's output names, so the guards compare like with like.

A path under the worktree root becomes relative to it, normalised ("./x", "x/" and "x/./y" are "x", "x" and "x/y");
the root itself is "."; a path outside the root stays absolute, normalised.
"""
import os
from pathlib import Path


def lane_rel_path(path: str, root: Path, *, canonical=Path.resolve) -> str:
    """path relative to root when under root or root resolved (macOS's /var is /private/var), else normalised."""
    p = os.path.normpath(path)
    if not os.path.isabs(p):
        return p
    for base in (os.path.normpath(str(root)), os.path.normpath(str(canonical(root)))):
        if p == base:
            return "."
        if p.startswith(base.rstrip("/") + "/"):
            return p[len(base.rstrip("/")) + 1:]
    return p
