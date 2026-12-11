# changed_tracked: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def changed_tracked(tree: str | Path) -> set[str]:
    """Committed files changed in the tree; none when git cannot read it (the restore must never fail a gate)."""
    if not Path(tree).is_dir():
        return set()
    try:
        r = git(tree, "diff", "--name-only", "HEAD", check=False)
    except OSError:
        return set()
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()
