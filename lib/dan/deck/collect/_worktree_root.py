"""_worktree_root: the worktree a folder is in, cached per folder."""
from pathlib import Path


def _worktree_root(ports, cache, cwd):
    """The first folder at or above cwd that holds a .git, else None."""
    if cwd not in cache.worktree_roots:
        p = Path(cwd)
        cache.worktree_roots[cwd] = next((str(d) for d in (p, *p.parents) if ports.files.exists(d / ".git")), None)
    return cache.worktree_roots[cwd]
