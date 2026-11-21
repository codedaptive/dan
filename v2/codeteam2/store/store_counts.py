"""Store.counts, bound in the class body in store/store.py."""


def counts(self):
    rows = self.db.execute("SELECT target, state, COUNT(*) n FROM messages GROUP BY target, state").fetchall()
    out = {}
    for r in rows:
        out.setdefault(r["target"], {})[r["state"]] = r["n"]
    return out
