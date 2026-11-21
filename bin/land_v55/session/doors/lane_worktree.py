from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_worktree(t, team, lane):
    if lane not in team["lanes"]:
        host.sys.exit(f"unknown lane '{lane}'")
    if team["lanes"][lane].get("ref"):
        host.sys.exit(f"lane '{lane}' is pinned to a ref; it has no branch to move")
    wt = host.lane_wt(t, lane, team["lanes"][lane])
    if host.head_branch(wt) != t.prefix + lane:
        host.sys.exit(f"{wt} is not on {t.prefix + lane}")
    return wt
