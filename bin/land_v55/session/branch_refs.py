from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def branch_refs(lines):
    """(checked_out, local, remote) for branch_leftovers: the branches the repo's worktrees have checked out, and
    {branch: sha} for refs/heads here and on origin, read through lines (git -C <repo> <args>, its non-empty lines)."""
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "") for l in lines("worktree", "list", "--porcelain")
                   if l.startswith("branch ")}
    local = {l.split()[1]: l.split()[0] for l in lines("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")}
    remote = {}
    for l in lines("ls-remote", "--heads", "origin"):
        sha, ref = l.split()
        remote[ref.replace("refs/heads/", "")] = sha
    return checked_out, local, remote
