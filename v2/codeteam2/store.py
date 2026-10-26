"""The message store: every message between sessions, durable and searchable.

The interface the rest of codeteam2 uses is the Store's public methods: add, get, pending, mark,
recent, after, counts. A QueueKit-backed store (moot) replaces this class by offering the same
methods; nothing else reads the database directly.

Shaped like a QueueKit item (id, queue, sender, recipient, kind, body, state, timestamps)
so the transport can move to moot (QueueKit items delivered by MCP push, once moot supports
push) without the rest of codeteam v2 changing. Until then the store is a SQLite file in the
team's folder and delivery is herdr's `agent prompt` (see scheduler.py).

States: queued (waiting for its recipient to be ready), delivered (handed to the session),
held (the recipient is blocked or missing; retried), dropped (a person or codeteam gave up).

A ride-along message (ride = 1) never starts or wakes its recipient: it waits and goes with the
next prompt that delivers something else (codeteam's own reports, such as patrol's; the spend
analysis, 2026-10-25: report stalls without waking the orchestrator each time).
"""
import datetime as dt
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           TEXT NOT NULL,
    channel      TEXT NOT NULL,
    sender       TEXT NOT NULL,
    kind         TEXT NOT NULL,
    recipient    TEXT NOT NULL,
    target       TEXT NOT NULL,
    body         TEXT NOT NULL,
    state        TEXT NOT NULL DEFAULT 'queued',
    attempts     INTEGER NOT NULL DEFAULT 0,
    delivered_at TEXT,
    note         TEXT
);
CREATE INDEX IF NOT EXISTS messages_target_state ON messages(target, state);
"""

# A runtime command (/compact, the resume line, /exit) travels as a message of this kind:
# delivered exactly like a message, but its body is typed as is.
RUNTIME = "RUNTIME"


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path, log_path: Path = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path = Path(log_path) if log_path else self.path.with_name("messages.log")
        self.db = sqlite3.connect(str(self.path), timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(messages)")}
        if "ride" not in cols:          # stores made before ride-along messages (2026-10-25)
            self.db.execute("ALTER TABLE messages ADD COLUMN ride INTEGER NOT NULL DEFAULT 0")

    def add(self, channel, sender, kind, recipient, target, body, ride=False):
        cur = self.db.execute(
            "INSERT INTO messages (ts, channel, sender, kind, recipient, target, body, ride) VALUES (?,?,?,?,?,?,?,?)",
            (now(), channel, sender, kind.upper(), recipient, target, body, 1 if ride else 0))
        mid = cur.lastrowid
        if kind.upper() != RUNTIME:
            with self.log_path.open("a") as f:
                f.write(f"{now()[:16].replace('T', ' ')} | #{mid} | {sender} | {kind.upper()} {recipient} | "
                        f"{' '.join(body.split())}\n")
        return mid

    def get(self, mid):
        return self.db.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()

    def pending(self, target=None):
        """Messages not yet delivered, oldest first (queued and held)."""
        q = "SELECT * FROM messages WHERE state IN ('queued','held')"
        args = ()
        if target:
            q += " AND target=?"
            args = (target,)
        return self.db.execute(q + " ORDER BY id", args).fetchall()

    def mark(self, mid, state, note=None):
        if state == "delivered":
            self.db.execute("UPDATE messages SET state=?, delivered_at=?, attempts=attempts+1, note=? WHERE id=?",
                            (state, now(), note, mid))
        elif state == "queued":
            self.db.execute("UPDATE messages SET state=?, note=? WHERE id=?", (state, note, mid))
        else:
            self.db.execute("UPDATE messages SET state=?, attempts=attempts+1, note=? WHERE id=?",
                            (state, note, mid))

    def recent(self, target=None, limit=20):
        q, args = "SELECT * FROM messages WHERE kind != ?", [RUNTIME]
        if target:
            q += " AND (target=? OR sender=?)"
            args += [target, target]
        rows = self.db.execute(q + " ORDER BY id DESC LIMIT ?", (*args, limit)).fetchall()
        return list(reversed(rows))

    def after(self, mid):
        """Team messages (not runtime commands) newer than mid, oldest first: for following live."""
        return self.db.execute("SELECT * FROM messages WHERE id > ? AND kind != ? ORDER BY id",
                               (mid, RUNTIME)).fetchall()

    def drop(self, mids, note):
        """Give up on messages (a person's decision): they leave the queue and stay on record."""
        for mid in mids:
            self.db.execute("UPDATE messages SET state='dropped', note=? WHERE id=? AND state IN ('queued','held')",
                            (note, mid))

    def counts(self):
        rows = self.db.execute("SELECT target, state, COUNT(*) n FROM messages GROUP BY target, state").fetchall()
        out = {}
        for r in rows:
            out.setdefault(r["target"], {})[r["state"]] = r["n"]
        return out
