"""Store.__init__, bound in the class body in store/store.py."""
import sqlite3
from pathlib import Path

from .constants import FLAG_NO_WAKE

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
    if "flags" not in cols:         # stores made before the flags bitmap (2026-10-29): no bit set
        try:
            self.db.execute("ALTER TABLE messages ADD COLUMN flags INTEGER NOT NULL DEFAULT 0")
        except sqlite3.OperationalError as e:
            # Two processes opening an old store at once both see no column; the second ALTER loses.
            if "duplicate column" not in str(e):
                raise
    # Queued rows still noted 'broadcast' without FLAG_NO_WAKE get the bit, so a deploy does not start the
    # sleeping sessions they wait for.
    self.db.execute("UPDATE messages SET flags=flags|? WHERE state='queued' AND note='broadcast' AND flags&?=0",
                    (FLAG_NO_WAKE, FLAG_NO_WAKE))
