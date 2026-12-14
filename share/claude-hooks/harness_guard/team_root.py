import os
from pathlib import Path

from harness_guard.config import HOME, MANIFEST


def team_root():
    """~/devlop/team-<product>, from the manifest's worktree_root, else from its product; None on any error."""
    try:
        from dan.manifest import reader
        m = reader.loads(Path(MANIFEST).read_text())
        root = m.get("worktree_root")
        if root:
            return Path(os.path.expanduser(root)).resolve()
        return (HOME / "devlop" / f"team-{m.get('product', '')}").resolve()
    except Exception:
        return None
