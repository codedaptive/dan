"""keep-sync: fast-forward a branch_keep branch (never the base) to origin's copy; under jj, through the reference guard.

A kept branch is one the team keeps beside the landing flow (the manifest's branch_keep): no landing moves it, and
the guard does not hold it, so this is the codeteam-land command that brings it to origin's copy. The move is a plain
fast-forward under the team's lock; anything that is not one is refused and leaves the branch as it was, and a
branch that is a symbolic ref is refused before the fetch. Install-hook runs just before
the move. Under jj it regenerates the guard from the manifest: a hook written while this branch was the base still
guards it and would refuse the move, and regenerating keeps the current base guarded. Under history ccwuji it writes
no guard and unsets codeteam's config hook, so the move goes ahead without it; if a hook.codeteam-land key is still
set after the unsets, install-hook stops with SystemExit and the move does not run. Both histories install the union logs.
"""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_keep_sync(team, a):
    host.require_v55("keep-sync", team)
    b = a.branch
    if host.git(team.repo, "check-ref-format", "--branch", b, check=False).returncode:
        host.die(f"keep-sync: {b!r} is not a branch name")
    if b == team.m.get("base", "main"):
        host.die(f"keep-sync: {b} is the base; only the landing flow moves it")
    if b not in team.m.get("branch_keep", []):
        host.die(f"keep-sync: {b} is not in branch_keep")
    ref = f"refs/heads/{b}"
    if ref in host.guarded_refs(team):
        host.die(f"keep-sync: {ref} is guarded; only the landing flow moves it")
    with host.Lock(team):
        where = _checked_out_in(team, ref)
        if where:
            host.die(f"keep-sync: {b} is checked out in {where}; a move would leave that worktree behind its branch")
        symref = host.git(team.repo, "symbolic-ref", "-q", ref, check=False)
        if not symref.returncode:
            target = symref.stdout.strip()
            host.die(f"keep-sync: {ref} is a symbolic ref to {target}; keep-sync moves only a branch of its own, "
                     f"and an update through it would move {target}")
        host.git(team.repo, "fetch", "origin", f"+{ref}:refs/remotes/origin/{b}")
        new = host.git(team.repo, "rev-parse", "--verify", f"refs/remotes/origin/{b}").stdout.strip()
        local = host.git(team.repo, "rev-parse", "--verify", "-q", ref, check=False)
        if local.returncode:
            host.die(f"keep-sync: there is no local {b} to fast-forward")
        old = local.stdout.strip()
        if old == new:
            print(f"{b} already at {new[:12]}")
            return
        if host.git(team.repo, "merge-base", "--is-ancestor", old, new, check=False).returncode:
            host.die(f"keep-sync: origin/{b} ({new[:12]}) is not a fast-forward of {b} ({old[:12]}); {b} is unchanged")
        host.cmd_install_hook(team, host.argparse_ns())
        host.git(team.repo, "update-ref", "-m", f"codeteam-land keep-sync: fast-forward to origin/{b}", ref, new, old)
    print(f"{b} {old[:12]} -> {new[:12]}")


def _checked_out_in(team, ref):
    """The path of the worktree that has ref checked out, or None."""
    path = None
    for line in host.git(team.repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line == f"branch {ref}":
            return path
    return None
