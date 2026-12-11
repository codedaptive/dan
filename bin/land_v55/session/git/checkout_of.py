from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def checkout_of(repo, branch):
    """The worktree that has `branch` checked out, or None.

    LIFTED lesson (_resolve_merge_workdir): a branch checked out in another
    worktree can only be moved inside that worktree; moving the ref from
    outside leaves that worktree's files and index behind the branch.
    """
    path = None
    for line in host.out(repo, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line == f"branch refs/heads/{branch}":
            return host.Path(path)
    return None
