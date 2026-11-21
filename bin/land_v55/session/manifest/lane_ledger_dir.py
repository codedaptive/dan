from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_ledger_dir(t, name, rec) -> Path:
    """Use the zone folder for v5 lanes without a ref, which have no standing worktree; otherwise use the lane worktree."""
    return t.lane_dir(name) if host._zone_folder_lane(t, rec) else host.lane_wt(t, name, rec)
