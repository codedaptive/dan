from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def tier_worktree(t, tier):
    if t.lab:
        host.sys.exit(f"lab teams have no {tier} step; lanes push straight to {t.base}")
    wt = t.tier_wt(tier)
    if host.head_branch(wt) != t.tier_branch(tier):
        host.sys.exit(f"{wt} is not on {t.tier_branch(tier)}")
    return wt
