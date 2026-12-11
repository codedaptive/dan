"""Store.after, bound in the class body in store/store.py."""
from .constants import RUNTIME


def after(self, mid):
    """Team messages (not runtime commands) newer than mid, oldest first: for following live."""
    return self.db.execute("SELECT * FROM messages WHERE id > ? AND kind != ? ORDER BY id",
                           (mid, RUNTIME)).fetchall()
