"""Store.recent, bound in the class body in store/store.py."""
from .constants import RUNTIME


def recent(self, target=None, limit=20):
    """The last rows to or from target: target exact, sender equal to target under str.lower(), the fold
    `Team.session` uses for a sender's display name (the patrol finds a lane's replies). Not COLLATE NOCASE: SQLite
    folds ASCII only."""
    q, args = "SELECT * FROM messages WHERE kind != ?", [RUNTIME]
    if target:
        self.db.create_function("py_lower", 1, str.lower, deterministic=True)
        q += " AND (target=? OR py_lower(sender)=?)"
        args += [target, target.lower()]
    rows = self.db.execute(q + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
    return list(reversed(rows))
