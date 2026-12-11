# archive_stashes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def archive_stashes(team):
    """Every stash (the repository's one stash list, shared by its worktrees) kept as refs/archive/v2/stash/<n>
    before anything is retired: nothing in progress is lost (Bob, 2026-11-07). The stash list itself is left."""
    n = 0
    for i, sha in enumerate(out(team.repo, "stash", "list", "--format=%H").splitlines()):
        git(team.repo, "update-ref", f"refs/archive/v2/stash/{i}", sha)
        n += 1
    return n
