from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def local_leftovers(t, local, ok):
    """The local branches outside the rule (not ok), sorted, for branch_leftovers; a v5.5 team's zone/<zone> is never
    one."""
    # A v5.5 team's zones are jj bookmarks (zone/<zone>), moved by its landing script and never pushed to refs/heads:
    # a refs/heads copy comes back as an untracked remote bookmark, which jj makes immutable, and the zone's next
    # squash fails (Orc-Mortar #4164, D417). So a local one is never outside the rule here.
    # v5.5 is read from the manifest or from the repo itself (a colocated jj repository has .jj), since a team's loop
    # may read a manifest of record that lacks the flag (mortar's, 2026-11-13).
    v55 = host.land_v55(t) or (host.Path(str(t.repo)) / ".jj").is_dir()
    return sorted(b for b in local if not ok(b) and not (v55 and b.startswith("zone/")))
