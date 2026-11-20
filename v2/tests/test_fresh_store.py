"""Fresh flags survive storage and migration of an existing database."""
import sqlite3

from codeteam2.store import Store


def test_fresh_and_plain_rows(tmp_path):
    store = Store(tmp_path / "messages.db")
    try:
        marked = store.add("general", "codeteam", "REQUEST", "a", "a", "work", fresh=True)
        plain = store.add("general", "codeteam", "NOTE", "a", "a", "later")
        assert (store.get(marked)["fresh"], store.get(plain)["fresh"]) == (1, 0)
    finally:
        store.db.close()


def test_pre_fresh_database_is_migrated_in_place(tmp_path):
    path = tmp_path / "messages.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
                channel TEXT NOT NULL, sender TEXT NOT NULL, kind TEXT NOT NULL,
                recipient TEXT NOT NULL, target TEXT NOT NULL, body TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                delivered_at TEXT, note TEXT, ride INTEGER NOT NULL DEFAULT 0,
                flags INTEGER NOT NULL DEFAULT 0);
            INSERT INTO messages (ts, channel, sender, kind, recipient, target, body)
            VALUES ('2026-01-01', 'general', 'codeteam', 'NOTE', 'a', 'a', 'old');
        """)
    store = Store(path)
    try:
        assert store.get(1)["fresh"] == 0
        mid = store.add("general", "codeteam", "REQUEST", "a", "a", "new", fresh=True)
        assert store.get(mid)["fresh"] == 1
    finally:
        store.db.close()
