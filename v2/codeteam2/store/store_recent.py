"""Store.recent, bound in the class body in store/store.py."""
from .constants import RUNTIME


def recent(self, target=None, limit=20):
    q, args = "SELECT * FROM messages WHERE kind != ?", [RUNTIME]
    if target:
        q += " AND (target=? OR sender=?)"
        args += [target, target]
    rows = self.db.execute(q + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
    return list(reversed(rows))
