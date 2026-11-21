"""Store.drop, bound in the class body in store/store.py."""


def drop(self, mids, note, awaiting=()):
    """Give up on messages (a person's decision): they leave the queue and stay on record. Queued and held
    messages are dropped, and a delivered one whose id is in awaiting (prompted, its turn not yet seen;
    the caller clears it from the session's state). Returns {mid: "dropped" or why it was not}, one entry
    per distinct id (a repeated id is dropped once); a row not dropped is left as it was. The UPDATE
    carries the state it read, so a row another process changed in between is reported, not overwritten."""
    out = {}
    for mid in dict.fromkeys(mids):
        m = self.get(mid)
        if not m:
            out[mid] = "not dropped: no such message"
            continue
        if m["state"] in ("queued", "held") or (m["state"] == "delivered" and mid in awaiting):
            cur = self.db.execute("UPDATE messages SET state='dropped', note=? WHERE id=? AND state=?",
                                  (note, mid, m["state"]))
            if cur.rowcount:
                out[mid] = "dropped"
                continue
            m = self.get(mid)       # changed since the read above: report what it is now
        if m["state"] == "delivered":
            out[mid] = "not dropped: delivered and its turn has run (the session has it)"
        else:
            out[mid] = f"not dropped: already {m['state']}"
    return out
