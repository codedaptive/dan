from __future__ import annotations

from collections.abc import Callable

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def cut_base(tree: str, zone: str, base: str, git: Callable[..., str | None]) -> str | None:
    """The commit plan-check reads a ccwuji request's changes from: the newer of tree's merge-base with zone/<zone> and
    its merge-base with base, the 40-hex commit the request was cut at, the rule share/claude-hooks/zone_guard/
    git_changes.py's _base follows for a record with a base (for one without, _base takes the zone's merge-base alone;
    plan-check refuses such a record before this runs). git is plan_check's _git (git verb args' stdout, or None after
    printing why), so a git failure, such as a base that names no commit, is None with git's line printed. Two
    merge-bases not one above the other are None after one line saying so, since no base is then safe to diff from."""
    zone_base = git(tree, "merge-base", f"refs/heads/zone/{zone}", "HEAD")
    if zone_base is None:
        return None
    cut = git(tree, "merge-base", base, "HEAD")
    if cut is None:
        return None
    # --independent drops the older of two commits in line, so one answer is the newer base.
    heads = git(tree, "merge-base", "--independent", zone_base.strip(), cut.strip())
    if heads is None:
        return None
    if len(heads.split()) != 1:
        print(f"plan-check: zone/{zone}'s merge-base {zone_base.strip()} and cut base {base}'s {cut.strip()} are not in"
              " line; nothing checked", file=host.sys.stderr)
        return None
    return heads.split()[0]
