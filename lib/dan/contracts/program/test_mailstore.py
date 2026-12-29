"""Wire the mailbox contracts to a disposable file or a fresh in-memory team."""
import sqlite3
from contextlib import closing
from queue import Queue
from threading import Barrier, Thread

import pytest

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.mailstore import SqliteMailStore
from dan.fakes.clock import FakeClock
from dan.fakes.mailstore import FakeMailStore


@pytest.fixture(params=["sqlite", "memory"])
def mailbox(request, tmp_path):
    if request.param == "memory":
        store = FakeMailStore(FakeClock())
        yield store, lambda: "".join(store.log)
    else:
        path = tmp_path / "team/messages.db"
        with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
            yield store, path.with_name("messages.log").read_text


@pytest.fixture
def mail(mailbox):
    return mailbox[0]


@pytest.fixture
def legacy_store(tmp_path, state, note):
    path = tmp_path / "old.db"
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        mid = store.add("general", "Orc", "NOTE", "all", "a", "hello")
        store.mark(mid, state, note)
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        for column in ("flags", "ride"):
            db.execute(f"ALTER TABLE messages DROP COLUMN {column}")
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        yield store, mid


@pytest.fixture
def read_only(mailbox, tmp_path):
    writer, _ = mailbox
    mid = writer.add("general", "Orc", "note", "Writer", "a", "kept")
    if isinstance(writer, FakeMailStore):
        writer.read_only = True
        yield writer, mid
    else:
        path = tmp_path / "team/messages.db"
        writer.close()
        for suffix in ("-wal", "-shm"):
            path.with_name(path.name + suffix).unlink(missing_ok=True)
        before = set(path.parent.iterdir())
        with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock(), read_only=True)) as reader:
            yield reader, mid
        assert set(path.parent.iterdir()) == before


def test_add_key_survives_reopen(tmp_path):
    path = tmp_path / "messages.db"
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        first = store.add("team", "Orc", "note", "All", "a", "first", key="order-1")
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        assert store.add("team", "Orc", "note", "All", "a", "changed", key="order-1") == first
        assert [(row["id"], row["body"]) for row in store.pending()] == [(first, "first")]
    assert [line[16:] for line in path.with_name("messages.log").read_text().splitlines()] == [
        f" | #{first} | Orc | NOTE All | first"
    ]


def test_add_key_concurrent_connections(tmp_path):
    path = tmp_path / "messages.db"
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())):
        pass
    ready = Barrier(2, timeout=10)
    results = Queue()

    def send(body):
        try:
            with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
                ready.wait()
                results.put(store.add("team", "Orc", "note", "All", "a", body, key="order-1"))
        except Exception as error:
            results.put(error)

    threads = [Thread(target=send, args=(body,), daemon=True) for body in ("first", "second")]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=45)
    assert all(not thread.is_alive() for thread in threads)
    ids = [results.get_nowait() for _ in threads]
    assert all(isinstance(mid, int) for mid in ids), ids
    assert ids[0] == ids[1]
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        rows = store.pending()
        assert len(rows) == 1
        assert rows[0]["id"] == ids[0]
        assert rows[0]["body"] in ("first", "second")
        body = rows[0]["body"]
    assert [line[16:] for line in path.with_name("messages.log").read_text().splitlines()] == [
        f" | #{ids[0]} | Orc | NOTE All | {body}"
    ]


def test_add_key_migrates_old_database(tmp_path):
    path = tmp_path / "old.db"
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("""CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, channel TEXT NOT NULL,
            sender TEXT NOT NULL, kind TEXT NOT NULL, recipient TEXT NOT NULL, target TEXT NOT NULL,
            body TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
            delivered_at TEXT, note TEXT, ride INTEGER NOT NULL DEFAULT 0, flags INTEGER NOT NULL DEFAULT 0
        )""")
        db.execute("INSERT INTO messages (ts, channel, sender, kind, recipient, target, body) "
                   "VALUES ('2026-01-01T00:00:00+00:00', 'team', 'Orc', 'NOTE', 'All', 'a', 'old')")
    with closing(SqliteMailStore(path, files=LocalFiles(), clock=SystemClock())) as store:
        first = store.add("team", "Orc", "note", "All", "a", "new", key="order-1")
        assert store.add("team", "Orc", "note", "All", "a", "changed", key="order-1") == first
        assert [(row["id"], row["body"]) for row in store.pending()] == [(1, "old"), (first, "new")]
    assert [line[16:] for line in path.with_name("messages.log").read_text().splitlines()] == [
        f" | #{first} | Orc | NOTE All | new"
    ]
