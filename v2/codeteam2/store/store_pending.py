"""Store.pending, bound in the class body in store/store.py."""


def pending(self, target=None, held=False):
    """Messages not yet delivered, oldest first: queued ones (the loop's to deliver), and with held=True
    held ones too (for counting what waits and settling mail named by a prompt that ran)."""
    q = "SELECT * FROM messages WHERE state IN ('queued','held')" if held else \
        "SELECT * FROM messages WHERE state='queued'"
    args = ()
    if target:
        q += " AND target=?"
        args = (target,)
    return self.db.execute(q + " ORDER BY id", args).fetchall()
