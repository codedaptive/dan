from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def local_leftovers(t, local, ok):
    """The local branches outside the rule (not ok), sorted, for branch_leftovers; a v5.5 team's zone/<zone> is never
    one."""
    # A v5.5 team's zone/<zone> branches are its landing script's, which moves them, so a local one is never outside
    # the rule here.
    v55 = host.land_v55(t)
    return sorted(b for b in local if not ok(b) and not (v55 and b.startswith("zone/")))
