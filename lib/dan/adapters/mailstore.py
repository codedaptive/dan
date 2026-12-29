"""Autocommit is intentional. Every guarded update checks state in SQLite."""
import sqlite3
from pathlib import Path

from dan.model.errors import FileError, MailError, TextError
from dan.model.mail import FLAG_NO_WAKE, RUNTIME, Drop, log_line
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.timefmt.stamp import stamp


class SqliteMailStore:
    def __init__(self, path: Path, log_path: Path | None = None, *, files: Files, clock: Clock, read_only=False):
        self.files, self.clock = files, clock
        path = Path(path)
        self.log_path = log_path or path.with_name("messages.log")
        try:
            if read_only:
                mode = "mode=ro" if files.exists(f"{path}-wal") else "mode=ro&immutable=1"
                self._db = sqlite3.connect(f"{path.absolute().as_uri()}?{mode}", uri=True)
            else:
                files.ensure_folder(path.parent)
                self._db = sqlite3.connect(path, timeout=30, isolation_level=None)
            self._db.row_factory = sqlite3.Row
            self._db.create_function("py_lower", 1, str.lower, deterministic=True)
            if not read_only:
                self._prepare()
        except (OSError, sqlite3.Error) as exc:
            if hasattr(self, "_db"):
                self._db.close()
            raise MailError(str(exc)) from exc

    def _prepare(self):
        self._db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, channel TEXT NOT NULL,
                sender TEXT NOT NULL, kind TEXT NOT NULL, recipient TEXT NOT NULL, target TEXT NOT NULL,
                body TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                delivered_at TEXT, note TEXT, ride INTEGER NOT NULL DEFAULT 0, flags INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS messages_target_state ON messages(target, state);
        """)
        columns = {r["name"] for r in self._db.execute("PRAGMA table_info(messages)")}
        number = "INTEGER NOT NULL DEFAULT 0"
        for column, definition in (("ride", number), ("flags", number), ("dispatch_key", "TEXT")):
            if column not in columns:
                try:
                    self._db.execute(f"ALTER TABLE messages ADD COLUMN {column} {definition}")
                except sqlite3.OperationalError as exc:
                    if "duplicate column" not in str(exc):
                        raise
        self._db.execute("CREATE UNIQUE INDEX IF NOT EXISTS messages_dispatch_key ON messages(dispatch_key) "
                         "WHERE dispatch_key IS NOT NULL")
        self._db.execute("UPDATE messages SET flags=flags|? WHERE state='queued' AND note='broadcast' AND flags&?=0",
                         (FLAG_NO_WAKE, FLAG_NO_WAKE))

    def close(self):
        self._db.close()

    def _write(self, sql, *args):
        try:
            return bool(self._db.execute(sql, args).rowcount)
        except (sqlite3.Error, OverflowError, UnicodeError) as exc:
            raise MailError(str(exc)) from exc

    def _rows(self, sql, *args):
        try:
            cursor = self._db.execute(sql, args)
            if all(column[0] != "dispatch_key" for column in cursor.description):
                return [dict(row) for row in cursor]
            rows = []
            for row in cursor:
                public = dict(row)
                public.pop("dispatch_key")
                rows.append(public)
            return rows
        except (sqlite3.Error, OverflowError, UnicodeError) as exc:
            raise MailError(str(exc)) from exc

    def add(self, channel, sender, kind, recipient, target, body, ride=False, flags=0, *, key=None):
        kind = kind.upper()
        try:
            with self._db:
                if key is not None:
                    self._db.execute("BEGIN IMMEDIATE")
                insert = self._db.execute(
                    "INSERT INTO messages (ts,channel,sender,kind,recipient,target,body,ride,flags,dispatch_key) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(dispatch_key) WHERE dispatch_key IS NOT NULL DO NOTHING",
                    (stamp(self.clock.now()), channel, sender, kind, recipient, target, body, int(bool(ride)), flags, key))
                mid = insert.lastrowid if key is None else self._db.execute(
                    "SELECT id FROM messages WHERE dispatch_key=?", (key,)).fetchone()["id"]
        except (sqlite3.Error, OverflowError, UnicodeError) as exc:
            raise MailError(str(exc)) from exc
        if insert.rowcount and kind != RUNTIME:
            try:
                self.files.append(self.log_path, log_line(stamp(self.clock.now()), mid, sender, kind, recipient, body))
            except (FileError, TextError) as exc:
                raise MailError(str(exc)) from exc
        return mid

    def get(self, mid):
        rows = self._rows("SELECT * FROM messages WHERE id=?", mid)
        return rows[0] if rows else None

    def pending(self, target=None, held=False):
        states = "('queued','held')" if held else "('queued')"
        query = f"SELECT * FROM messages WHERE state IN {states}"
        if target:
            return self._rows(query + " AND target=? ORDER BY id", target)
        return self._rows(query + " ORDER BY id")

    def mark(self, mid, state, note=None, flags=0, only_from=None):
        sql = "UPDATE messages SET state=?, note=?, flags=flags|?, attempts=attempts+?"
        values = [state, note, flags, int(state != "queued")]
        if state == "delivered":
            sql += ", delivered_at=?"
            values.append(stamp(self.clock.now()))
        return self._write(sql + " WHERE id=? AND (? IS NULL OR state=?)", *values, mid, only_from, only_from)

    def settle_held(self, target, mids, note):
        return [mid for mid in sorted(set(mids)) if self._write(
            "UPDATE messages SET state='delivered', delivered_at=?, note=? WHERE id=? AND target=? AND state='held'",
            stamp(self.clock.now()), note, mid, target)]

    def release(self, target, note):
        ids = self._rows("SELECT id FROM messages WHERE target=? AND state='held' ORDER BY id", target)
        for row in ids:
            self.mark(row["id"], "queued", note, only_from="held")
        return [row["id"] for row in ids]

    def drop(self, mids, note, awaiting=()):
        waiting = set(awaiting)
        out = {}
        for mid in dict.fromkeys(mids):
            state = (self.get(mid) or {}).get("state")
            refusal = Drop.refusal(state, mid in waiting)
            if refusal:
                out[mid] = refusal
            elif self._write("UPDATE messages SET state='dropped', note=? WHERE id=? AND state=?", note, mid, state):
                out[mid] = Drop.DROPPED
            else:
                current = (self.get(mid) or {}).get("state")
                out[mid] = Drop.refusal(current) or f"not dropped: already {current}"
        return out

    def recent(self, target=None, limit=20):
        query, values = "SELECT * FROM messages WHERE kind!=?", [RUNTIME]
        if target:
            query += " AND (target=? OR py_lower(sender)=?)"
            values.extend((target, target.lower()))
        return self._rows(query + " ORDER BY id DESC LIMIT ?", *values, limit)[::-1]

    def after(self, mid):
        return self._rows("SELECT * FROM messages WHERE id>? AND kind!=? ORDER BY id", mid, RUNTIME)

    def counts(self):
        result = {}
        for row in self._rows("SELECT target, state, COUNT(*) n FROM messages GROUP BY target,state"):
            result.setdefault(row["target"], {})[row["state"]] = row["n"]
        return result

    def delivery_window(self, since):
        return self._rows("SELECT id, ts, state, delivered_at FROM messages WHERE kind!=? "
                          "AND (ts>=? OR delivered_at>=? OR state IN ('queued','held')) ORDER BY id",
                          RUNTIME, since, since)

    def delivery_parties(self, mid):
        rows = self._rows("SELECT sender, recipient, target, ride FROM messages WHERE id=?", mid)
        return rows[0] if rows else None

    def previews(self, limit, characters):
        return self._rows("SELECT id, ts, sender, kind, recipient, target, substr(body, 1, ?) AS body "
                          "FROM messages WHERE kind!=? ORDER BY id DESC LIMIT ?", characters, RUNTIME, limit)

    def traffic(self):
        return self._rows("SELECT ts, sender, target, kind FROM messages ORDER BY id")

    def latest_id(self):
        return self._rows("SELECT COALESCE(MAX(id),0) AS latest FROM messages")[0]["latest"]
