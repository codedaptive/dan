from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_mirror(t, remote, local, allow, lines):
    """(mirror, extra_remote, behind) for branch_leftovers under [land] v55: the base, branch_keep and allow-glob names
    are compared on refs/heads, every other branch on its refs/backup/<branch> copy (S-23). remote and local map each
    refs/heads branch, on the remote and here, to its tip. extra_remote, sorted, lists the leftovers on the remote:
    each refs/heads branch outside those names, and, as refs/backup/<branch>, each backup of a branch outside them
    that has no local branch. branch_leftovers then drops from it a non-lab team's integration and landing branches and
    the wo/* and req/* ones whose work order or request is not finished.
    behind(branch, local_sha) is True when the branch is compared on refs/backup, its backup differs from local_sha,
    and the backup is an ancestor of local_sha in the local repository (`git merge-base <backup> <local>` prints the
    backup): the next push catches it up. A backup git does not have locally prints nothing, so it counts as
    differing. Heads names, missing backups and equal tips make no git call."""
    backup = {ref.replace("refs/backup/", "", 1): sha
              for sha, ref in (l.split() for l in lines("ls-remote", "origin", "refs/backup/*"))}
    heads_name = lambda b: (b == t.base or b in t.m.get("branch_keep", [])
                            or any(host.fnmatch.fnmatch(b, g) for g in allow))
    mirror = lambda b: remote.get(b) if heads_name(b) else backup.get(b)
    extra_remote = sorted([*(b for b in remote if not heads_name(b)),
                           *(f"refs/backup/{b}" for b in backup if b not in local and not heads_name(b))])

    def behind(b, local_sha):
        s = None if heads_name(b) else backup.get(b)
        return s is not None and s != local_sha and lines("merge-base", s, local_sha) == [s]
    return mirror, extra_remote, behind
