"""Store.recent, bound in the class body in store/store.py."""
from .constants import RUNTIME


def recent(self, target=None, limit=20):
    """The last rows to or from target: target exact, sender in any case (the patrol finds a lane's replies)."""
    q, args = "SELECT * FROM messages WHERE kind != ?", [RUNTIME]
    if target:
        q += " AND (target=? OR sender=? COLLATE NOCASE)"
        args += [target, target]
    rows = self.db.execute(q + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
    return list(reversed(rows))
