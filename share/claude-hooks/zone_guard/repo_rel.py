import os

from zone_guard.worktree_root import worktree_root


def repo_rel(p):
    wt = worktree_root(p)
    if wt is None:
        return None
    rel = os.path.relpath(p, wt)
    return "" if rel == "." else rel
