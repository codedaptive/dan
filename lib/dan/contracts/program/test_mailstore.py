"""Wire the mailbox contracts to a disposable file or a fresh in-memory team."""
import sqlite3
from contextlib import closing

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
