"""Store.mark, bound in the class body in store/store.py."""
from .now import now


def mark(self, mid, state, note=None, flags=0, only_from=None):
    """Set a message's state (delivered and held count as an attempt). flags: bits to set (ORed in).
    only_from: apply only while the row is in that state, so a change another process made since the
    caller read the row (a drop) is not overwritten. Returns True when a row changed."""
    where, args = " WHERE id=?", [mid]
    if only_from is not None:
        where += " AND state=?"
        args.append(only_from)
    if state == "delivered":
        sql, vals = ("UPDATE messages SET state=?, delivered_at=?, attempts=attempts+1, note=?, flags=flags|?",
                     [state, now(), note, flags])
    elif state == "queued":
        sql, vals = "UPDATE messages SET state=?, note=?, flags=flags|?", [state, note, flags]
    else:
        sql, vals = ("UPDATE messages SET state=?, attempts=attempts+1, note=?, flags=flags|?",
                     [state, note, flags])
    return self.db.execute(sql + where, (*vals, *args)).rowcount > 0
