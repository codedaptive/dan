from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def close_fixes(team: Team, change_id: str) -> list[str]:
    """At the publish of change_id: take its entry out of FIXES_FILE and close each finding it names that is still
    open, fixed by change_id. Returns the IDs it closed. No entry: [] and no write. The entry is taken under
    FindingsLock (a squash may record fixes at the same time), which is released before update_finding takes it."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if change_id not in record:
            return []
        fixes = record.pop(change_id)
        host.save_record(path, record)
    closed = [fid for fid in fixes if (host.find_finding(team, fid) or {}).get("state") == "open"]
    for fid in closed:
        host.update_finding(team, fid, state="closed", fixed_by=change_id, closed=host.now())
    return closed
