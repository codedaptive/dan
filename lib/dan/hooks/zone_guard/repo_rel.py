import os

from dan.hooks.zone_guard.worktree_root import worktree_root


def repo_rel(ctx, p):
    wt = worktree_root(ctx, p)
    if wt is None:
        return None
    rel = os.path.relpath(p, wt)
    return "" if rel == "." else rel
