from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_mirror(t, remote, local, allow, lines):
    """Return the mirror lookup, sorted remote leftover candidates and backup lag predicate.
    Compare zone/* on refs/backup even after a rewrite. Other branches use refs/heads
    for the base, branch_keep and allow globs, otherwise refs/backup. A differing backup
    counts as behind for any zone branch, but only for ancestors on other branches.
    branch_leftovers filters the candidates for team, work order and request refs."""
    backup = {ref.replace("refs/backup/", "", 1): sha
              for sha, ref in (l.split() for l in lines("ls-remote", "origin", "refs/backup/*"))}
    heads_name = lambda b: (b == t.base or b in t.m.get("branch_keep", [])
                            or any(host.fnmatch.fnmatch(b, g) for g in allow))
    def mirror(b):
        return backup.get(b) if b.startswith("zone/") or not heads_name(b) else remote.get(b)

    extra_remote = sorted([*(b for b in remote if not heads_name(b)),
                           *(f"refs/backup/{b}" for b in backup if b not in local and not heads_name(b))])

    def behind(b, local_sha):
        sha = backup.get(b)
        if sha is None or sha == local_sha:
            return False
        if b.startswith("zone/"):
            return True
        return not heads_name(b) and lines("merge-base", sha, local_sha) == [sha]
    return mirror, extra_remote, behind
