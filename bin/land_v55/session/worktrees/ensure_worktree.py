from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def ensure_worktree(t, team, path: Path, branch, start=None, repo=None) -> bool:
    """LIFTED (create_worktree): an existing worktree is reused, never
    recreated. Adapted: the path must belong to the repository, and a
    repo-wide prune runs only when git reports stale metadata for this
    exact path -- other worktrees in flight are left alone.

    Every worktree is on a branch. An existing branch is checked out; a new
    one is cut from `start`. A landing team's integration or landing branch
    in its own repository is refused before anything is touched
    (refuse_landing_checkout): codeteam-land moves those branches."""
    repo = repo or t.repo
    host.refuse_landing_checkout(t, branch, repo)
    if path.exists():
        if host.common_dir(path) != host.common_dir(repo):
            host.sys.exit(f"{path} exists and is not a worktree of {repo}")
        host.clean_git_locks(path)
        if host.head_branch(path) != branch:
            host.warn(f"{path} is on '{host.head_branch(path) or 'no branch'}', not {branch}")
        host.say_line(f"worktree {path.name}: reused")
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    new_branch = None
    if host.branch_exists(repo, branch):
        args = ["worktree", "add", path, branch]
    else:
        args = ["worktree", "add", "-b", branch, path, start]
        new_branch = branch
    r = host.git(repo, *args, check=False)
    if r.returncode and "missing but" in r.stderr:
        host.git(repo, "worktree", "prune")          # LIFTED: prune before add
        r = host.git(repo, *args, check=False)
    if r.returncode:
        host.sys.exit(f"git {' '.join(map(str, args))} failed:\n{r.stderr.strip()}")
    host.remember(team, "created_worktrees", {"path": str(path), "repo": str(repo)})
    if new_branch:
        host.remember(team, "created_branches", {"name": new_branch, "repo": str(repo)})
        if repo == t.repo:
            host.guard_push(t, new_branch)
    host.say_line(f"worktree {path.name}: created on {branch}")
    return True
