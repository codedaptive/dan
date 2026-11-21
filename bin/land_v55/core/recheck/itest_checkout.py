# itest_checkout: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def itest_checkout(team: Team, M: str) -> Path:
    tree = team.dir / "itest"
    if tree.exists():
        r = git(tree, "checkout", "-q", "--detach", M, check=False)
        if r.returncode:
            # Restore test-modified files and overwrite obstructions without cleaning away warm build output.
            r = git(tree, "checkout", "-q", "-f", "--detach", M, check=False)
    else:
        r = git(team.repo, "worktree", "add", "--detach", str(tree), M, check=False)
        if r.returncode and "already registered worktree" in (r.stderr or ""):
            # The folder was deleted and git still lists it (codeteam-jj #4022): -f reuses this path's entry alone.
            r = git(team.repo, "worktree", "add", "-f", "--detach", str(tree), M, check=False)
        if r.returncode == 0:
            codeteam_tm.exclude([tree])     # the landing tool's own tree and its builds: none of it is backed up (Q-58)
    if r.returncode:
        raise CheckoutFailed(M, r.stderr.strip())
    return tree
