from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_mirror(t, remote, allow, lines):
    """(mirror, extra_remote) for branch_leftovers under [land] v55: the base, branch_keep and allow-glob names are
    compared on refs/heads, every other branch on its refs/backup/<branch> copy (S-23); a refs/heads branch outside
    those names is a leftover on the remote."""
    backup = {ref.replace("refs/backup/", "", 1): sha
              for sha, ref in (l.split() for l in lines("ls-remote", "origin", "refs/backup/*"))}
    heads_name = lambda b: (b == t.base or b in t.m.get("branch_keep", [])
                            or any(host.fnmatch.fnmatch(b, g) for g in allow))
    mirror = lambda b: remote.get(b) if heads_name(b) else backup.get(b)
    extra_remote = sorted(b for b in remote if not heads_name(b))
    return mirror, extra_remote
