import sys

from ..scheduler import last_mids


def cmd_drop(team, rt, a):
    """Drop messages by id, one line per distinct id (a repeated id counts once), exit 1 when any was not
    dropped. A message prompted and still
    awaiting its turn (in a session's last_mids with awaiting_turn) is dropped too, and taken out of that
    session's state so the loop does not put it back. The loop may save an older state over this one; its
    redeliver leaves a message that is no longer delivered, so the drop holds either way."""
    ids = list(dict.fromkeys(int(x.lstrip("#")) for x in a.ids))      # de-duplicated, order kept
    st = team.load_state()
    recs = [r for r in st.values() if isinstance(r, dict) and r.get("awaiting_turn")]
    awaiting = {mid for r in recs for mid in last_mids(r)}
    got = rt.store.drop(ids, a.note or "dropped by hand", awaiting=awaiting)
    for mid in ids:
        print(f"#{mid} dropped (kept on record in the store)" if got[mid] == "dropped" else f"#{mid} {got[mid]}")
    gone = {mid for mid, r in got.items() if r == "dropped"}
    changed = False
    for r in recs:
        left = [mid for mid in last_mids(r) if mid not in gone]
        if len(left) == len(last_mids(r)):
            continue
        r.update({"last_mids": left, "last_mid": None})
        if not left:
            r["awaiting_turn"] = False
        changed = True
    if changed:
        team.save_state(st)
    if len(gone) < len(ids):
        sys.exit(1)
