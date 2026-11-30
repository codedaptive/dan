from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def lane_ledger_dir(t, name, rec) -> Path:
    """Use the lane folder (workcrews/<lane>) for a v5 lane without a ref, which has no standing worktree;
    otherwise use the lane worktree. On a v5.5 team the coordinator's session starts in its zone folder once that
    folder is ready, but its ledger stays here."""
    return t.lane_dir(name) if host._zone_folder_lane(t, rec) else host.lane_wt(t, name, rec)
