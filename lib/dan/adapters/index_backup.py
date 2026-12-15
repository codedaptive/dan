"""Read the live database through SQLite so its committed WAL pages are included."""

import sqlite3
from contextlib import closing
from pathlib import Path


class SQLiteBackup:
    def snapshot(self, source: Path, target: Path) -> None:
        try:
            uri = source.absolute().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(target)) as dst:
                src.backup(dst)
        except sqlite3.Error as error:
            raise OSError(str(error)) from error

    def nodes(self, database: Path, path: str) -> list[tuple] | None:
        """The enclosing-symbol query needs both line bounds, unavailable through the CLI."""
        try:
            with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
                return db.execute(
                    "SELECT kind, name, start_line, end_line FROM nodes WHERE file_path = ?", (path,)
                ).fetchall()
        except (OSError, sqlite3.Error):
            return None
