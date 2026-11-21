# landed_refs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

LANDED_ARCHIVES = "refs/archive/landing*"      # a copy of landing kept before a history rewrite is landed work too


def landed_refs(team: Team, cwd) -> list[str]:
    """landing, integration and every archived copy of landing: whatever is reachable from them is not a work
    order's own (moot, 2026-11-11: landing's messages were rewritten, so trees cut before the rewrite hold the old
    hashes, which only the archive keeps)."""
    archived = []
    try:
        found = git(cwd, "for-each-ref", "--format=%(refname)", LANDED_ARCHIVES, check=False)
        if found.returncode == 0:
            archived = (getattr(found, "stdout", "") or "").split()
    except OSError:                     # no such folder: nothing archived to exclude
        pass
    return [f"refs/heads/{team.landing}", f"refs/heads/{team.integration}", *archived]
