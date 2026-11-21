from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def unit_worktree(t, team, lane, feature):
    host.lane_worktree(t, team, lane)
    wt = t.unit_wt(lane, feature)
    if not wt.exists():
        host.sys.exit(f"no worker worktree for feature '{feature}' in lane {lane}; "
                 f"create it with `{t.cmd('unit')} {lane} {feature}`")
    if host.head_branch(wt) != t.unit_branch(lane, feature):
        host.sys.exit(f"{wt} is not on {t.unit_branch(lane, feature)}")
    return wt
