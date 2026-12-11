"""Store.get, bound in the class body in store/store.py."""


def get(self, mid):
    return self.db.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
