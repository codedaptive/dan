"""Store.add, bound in the class body in store/store.py."""
from .constants import RUNTIME
from .now import now


def add(self, channel, sender, kind, recipient, target, body, ride=False, flags=0):
    cur = self.db.execute(
        "INSERT INTO messages (ts, channel, sender, kind, recipient, target, body, ride, flags) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (now(), channel, sender, kind.upper(), recipient, target, body, 1 if ride else 0, flags))
    mid = cur.lastrowid
    if kind.upper() != RUNTIME:
        with self.log_path.open("a") as f:
            f.write(f"{now()[:16].replace('T', ' ')} | #{mid} | {sender} | {kind.upper()} {recipient} | "
                    f"{' '.join(body.split())}\n")
    return mid
