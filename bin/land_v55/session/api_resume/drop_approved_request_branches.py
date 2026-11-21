from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def drop_approved_request_branches(t, team, dry_run, only_lane="") -> int:
    """R-193 for request leads: once a feature is approved, every request worktree branch its lanes'
    ledgers recorded for it goes, here and on GitHub, superseded attempts included. Once per feature."""
    n = 0; done = []
    for f, rec in team.get("features", {}).items():
        if not rec.get("approved") or rec.get("request_branches_dropped"):
            continue
        for lane, ids in host._ledger_rows_for(t, team, f):
            if only_lane and lane != only_lane:
                continue
            n += host.drop_request_branches(t, ids, f"feature {f} approved", dry_run)
        if not dry_run and not only_lane:
            done.append(f)
    if done:
        with_lock = host.load_team(t, write=True)
        for f in done:
            if f in with_lock.get("features", {}):
                with_lock["features"][f]["request_branches_dropped"] = True
        host.save_json(t.team_file, with_lock)
        host.release_team_lock()
    return n
