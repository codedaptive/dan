# restore_build_changes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def restore_build_changes(rec: dict, before: set[str]) -> list[str]:
    """Put back committed files a Stage 2 build changed: a cargo build rewrites a stale Cargo.lock, and the change
    then stops `git merge integration` in the tree, or a set's checkout back to its branch (tessera #3945,
    2026-11-12: r24-vcs-tools-switch's merge failed with no conflict to act on). Landing takes the commit, never the
    tree, so nothing the build wrote could land; files changed before the batch are left alone."""
    changed = sorted(changed_tracked(rec["tree"]) - before)
    if changed:
        git(rec["tree"], "checkout", "-q", "HEAD", "--", *changed)
        print(f"{rec['wo']}: the build changed {', '.join(changed)}, which the commit holds; restored as committed. "
              f"A build that rewrites a committed file means the file is stale at "
              f"{out(rec['tree'], 'rev-parse', '--short=10', 'HEAD')}: the zone that owns it commits the regenerated one.")
    return changed
