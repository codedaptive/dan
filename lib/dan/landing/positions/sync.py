"""keep-sync: fast-forward a branch_keep branch (never the base) to origin's copy.

A kept branch is one the team keeps beside the landing flow (the manifest's branch_keep): no landing moves it, and
the guard does not hold it, so this is the codeteam-land command that brings it to origin's copy. The move is a plain
fast-forward under the team's lock; anything that is not one is refused and leaves the branch as it was, and a
branch that is a symbolic ref is refused before the fetch. Install-hook runs just before
the move: it writes no guard and unsets codeteam's config hook, so the move goes ahead without it; if a
hook.codeteam-land key is still set after the unsets, install-hook stops with SystemExit and the move does not run. It
also installs the union logs. When it has nothing to change it prints "install-hook: already done" and the move
still runs.
"""

from __future__ import annotations

from types import SimpleNamespace

from dan.landing.folders.guards import require_landing
from dan.landing.hook.attributes import cmd_install_hook, guarded_refs
from dan.landing.landing.workspace import Lock
from dan.landing.shared.commands import die, git
from dan.landing.shared.remote_timeout import remote_timeout
from dan.landing.shared.timed_out import timed_out
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts


def cmd_keep_sync(ports: LandingPorts, team, a):
    require_landing(ports, "keep-sync", team)
    b = a.branch
    if git(ports, team.repo, "check-ref-format", "--branch", b, check=False).returncode:
        die(ports, f"keep-sync: {b!r} is not a branch name")
    if b == team.m.get("base", "main"):
        die(ports, f"keep-sync: {b} is the base; only the landing flow moves it")
    if b not in team.m.get("branch_keep", []):
        die(ports, f"keep-sync: {b} is not in branch_keep")
    ref = f"refs/heads/{b}"
    if ref in guarded_refs(team):
        die(ports, f"keep-sync: {ref} is guarded; only the landing flow moves it")
    with Lock(ports, team):
        where = _checked_out_in(ports, team, ref)
        if where:
            die(ports, f"keep-sync: {b} is checked out in {where}; a move would leave that worktree behind its branch")
        symref = git(ports, team.repo, "symbolic-ref", "-q", ref, check=False)
        if not symref.returncode:
            target = symref.stdout.strip()
            die(ports,
                f"keep-sync: {ref} is a symbolic ref to {target}; keep-sync moves only a branch of its own, "
                f"and an update through it would move {target}"
            )
        _fetch(ports, team, b, ref)
        new = git(ports, team.repo, "rev-parse", "--verify", f"refs/remotes/origin/{b}").stdout.strip()
        local = git(ports, team.repo, "rev-parse", "--verify", "-q", ref, check=False)
        if local.returncode:
            die(ports, f"keep-sync: there is no local {b} to fast-forward")
        old = local.stdout.strip()
        if old == new:
            ports.output(f"{b} already at {new[:12]}")
            return
        if git(ports, team.repo, "merge-base", "--is-ancestor", old, new, check=False).returncode:
            die(ports, f"keep-sync: origin/{b} ({new[:12]}) is not a fast-forward of {b} ({old[:12]}); {b} is unchanged")
        cmd_install_hook(ports, team, SimpleNamespace())
        git(ports, team.repo, "update-ref", "-m", f"codeteam-land keep-sync: fast-forward to origin/{b}", ref, new, old)
    ports.output(f"{b} {old[:12]} -> {new[:12]}")


def _fetch(ports: LandingPorts, team, b, ref):
    """Fetch origin's copy of ref into refs/remotes/origin/<b>; a fetch past its deadline dies, exit 1."""
    try:
        git(ports, team.repo, "fetch", "origin", f"+{ref}:refs/remotes/origin/{b}", timeout=remote_timeout(team))
    except GitError as error:
        if (token := timed_out(error)) is None:
            raise
        die(ports, f"keep-sync: fetch of origin/{b} {token}; {b} is unchanged", 1)


def _checked_out_in(ports: LandingPorts, team, ref):
    """The path of the worktree that has ref checked out, or None."""
    path = None
    for line in git(ports, team.repo, "worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree ") :]
        elif line == f"branch {ref}":
            return path
    return None
