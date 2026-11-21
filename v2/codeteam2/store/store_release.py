"""Store.release, bound in the class body in store/store.py."""


def release(self, target, note):
    """Put a session's held messages back in the queue (something changed for it); their ids, oldest first."""
    mids = [r["id"] for r in self.db.execute("SELECT id FROM messages WHERE target=? AND state='held' ORDER BY id",
                                             (target,))]
    for mid in mids:
        self.db.execute("UPDATE messages SET state='queued', note=? WHERE id=? AND state='held'", (note, mid))
    return mids
