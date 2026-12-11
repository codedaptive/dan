from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def close_fixes(team: Team, change_id: str) -> list[str]:
    """At the publish of change_id, or a later publish's retry of its leftover entry: read its entry in FIXES_FILE
    (under FindingsLock, a squash may record fixes at the same time; released before update_finding and
    close_slow_followups take it), close each finding it names that is still open, fixed by change_id, and close its
    slow#N slow-tests follow-ups (_close_slow). Only once every close has returned does _drop_entry take the entry's
    ids out of the file, so a raise propagates and leaves the entry stored.
    Returns the finding IDs it closed, then the slow#N IDs this change closed, in entry order. No file or no entry: []
    and no write."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    with host.FindingsLock(team):
        fixes = host.json.loads(path.read_text() or "{}").get(change_id)
    if fixes is None:
        return []
    closed = [fid for fid in fixes if not host.re.fullmatch(r"slow#\d+", fid)
              and (host.find_finding(team, fid) or {}).get("state") == "open"]
    for fid in closed:
        host.update_finding(team, fid, state="closed", fixed_by=change_id, closed=host.now())
    closed += _close_slow(team, change_id, fixes)
    _drop_entry(team, path, change_id, fixes)
    return closed


def _close_slow(team: Team, change_id: str, fixes: list[str]) -> list[str]:
    """Closes the slow#N ids in fixes through close_slow_followups, once, by change_id, and returns those whose
    follow-up, read after the close, is closed by change_id, in entry order. No slow#N id: [] and no call."""
    slow = [fid for fid in fixes if host.re.fullmatch(r"slow#\d+", fid)]
    if not slow:
        return []
    host.close_slow_followups(team, {"wo": change_id, "slow_fixes": slow}, host.now())
    mine = {x.get("id") for x in host.load_slow_tests(team)
            if x.get("state") == "closed" and x.get("closed_by") == change_id}
    return [fid for fid in slow if fid in mine]


def _drop_entry(team: Team, path: Path, change_id: str, fixes: list[str]) -> None:
    """Under FindingsLock, re-reads the file and removes fixes from change_id's entry, keeping ids recorded since;
    deletes the entry when it is left empty and saves once. Entry gone by then: no write."""
    with host.FindingsLock(team):
        record = host.json.loads(path.read_text() or "{}")
        if change_id not in record:
            return
        rest = [fid for fid in record[change_id] if fid not in fixes]
        if rest:
            record[change_id] = rest
        else:
            del record[change_id]
        host.save_record(path, record)
