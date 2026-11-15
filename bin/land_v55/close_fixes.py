from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def close_fixes(team: Team, change_id: str) -> list[str]:
    """At the publish of change_id: take its entry out of FIXES_FILE, close each finding it names that is still open,
    fixed by change_id, and close its slow#N slow-tests follow-ups (close_slow_followups, once, by change_id).
    Returns the finding IDs it closed, then each slow#N ID whose follow-up, read after the close, is closed by
    change_id, in entry order. No entry: [] and no write. The entry is taken under FindingsLock (a squash may record
    fixes at the same time), which is released before update_finding and close_slow_followups take it."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if change_id not in record:
            return []
        fixes = record.pop(change_id)
        host.save_record(path, record)
    slow = [fid for fid in fixes if host.re.fullmatch(r"slow#\d+", fid)]
    closed = [fid for fid in fixes if fid not in slow and (host.find_finding(team, fid) or {}).get("state") == "open"]
    for fid in closed:
        host.update_finding(team, fid, state="closed", fixed_by=change_id, closed=host.now())
    if not slow:
        return closed
    host.close_slow_followups(team, {"wo": change_id, "slow_fixes": slow}, host.now())
    mine = {x.get("id") for x in host.load_slow_tests(team)
            if x.get("state") == "closed" and x.get("closed_by") == change_id}
    return closed + [fid for fid in slow if fid in mine]
