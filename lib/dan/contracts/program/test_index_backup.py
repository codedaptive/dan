"""Supply a database with a committed row, including a live WAL on disk."""

import sqlite3
from contextlib import closing

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.index_backup import SQLiteBackup
from dan.fakes.index_backup import MemoryBackup


@pytest.fixture(params=["memory", "sqlite"])
def database(request, tmp_path, shared_files):
    source = tmp_path / "db #1.sqlite"
    memory = request.param == "memory"
    files = shared_files if memory else LocalFiles()
    backup = MemoryBackup(files) if memory else SQLiteBackup()
    with closing(sqlite3.connect(":memory:" if memory else source)) as db:
        db.execute("pragma journal_mode=wal")
        db.execute("create table records (value text)")
        db.execute("insert into records values ('original')")
        db.execute("create table nodes (file_path text, kind text, name text, start_line integer, end_line integer)")
        db.execute("insert into nodes values ('a.py', 'method', 'run', 4, 18)")
        db.commit()
        if memory:
            files.write(source, db.serialize())
            backup.symbols[source] = {"a.py": [("method", "run", 4, 18)]}

        def read(target):
            with closing(sqlite3.connect(":memory:" if memory else target)) as copy:
                if memory:
                    copy.deserialize(files.read_bytes(target))
                return copy.execute("select value from records").fetchone()[0]

        yield backup, files, source, read
