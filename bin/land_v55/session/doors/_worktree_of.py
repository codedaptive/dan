from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _worktree_of(t, branch):
    """The path of the worktree that has `branch` checked out, else None."""
    path = None
    for l in host.git(t.repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if l.startswith("worktree "):
            path = l.split(" ", 1)[1]
        elif l == f"branch refs/heads/{branch}":
            return host.Path(path)
    return None
