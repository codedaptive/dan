from dan.scheduler.last_mids import last_mids


def cmd_drop(ports, team, rt, a):
    """Drop messages by id, one line per distinct id (a repeated id counts once), exit 1 when any was not
    dropped. A message prompted and still awaiting its turn (in a session's last_mids with awaiting_turn) is
    dropped too, and taken out of that session's state so the loop does not put it back. The drop and that
    removal are made on the current state under the state lock, so a tick saving after it keeps the removal."""
    ids = list(dict.fromkeys(int(x.lstrip("#")) for x in a.ids))      # de-duplicated, order kept
    with team.state_lock():
        disk = team._read_state()
        recs = [r for r in disk.values() if isinstance(r, dict) and r.get("awaiting_turn")]
        got = rt.store.drop(ids, a.note or "dropped by hand", awaiting={mid for r in recs for mid in last_mids(r)})
        gone = {mid for mid, r in got.items() if r == "dropped"}
        if _take_out(recs, gone):
            team._write_state(disk)
    for mid in ids:
        ports.out(f"#{mid} dropped (kept on record in the store)" if got[mid] == "dropped" else f"#{mid} {got[mid]}")
    if len(gone) < len(ids):
        raise SystemExit(1)


def _take_out(recs, gone):
    """Remove the gone mids from each record's last_mids, its awaiting_turn ended when none is left; True if any
    record changed."""
    changed = False
    for r in recs:
        left = [mid for mid in last_mids(r) if mid not in gone]
        if len(left) == len(last_mids(r)):
            continue
        r.update({"last_mids": left, "last_mid": None})
        if not left:
            r["awaiting_turn"] = False
        changed = True
    return changed
