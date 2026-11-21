"""Tests for codeteam2.deck.collect: each reader over fixture files, the build queue's job files, queue.toml and
runner record, the disk scanner, the readers that follow a growing file, the Cache across refreshes, the status-line
records, broadcasts, team manifests, and collect() end to end over a fixture team folder.

Every path is a tempdir fixture, herdr is a fake and ps is text: no live team, no herdr, no git, no network.
collect is imported inside each class's setUp, so a class whose module is missing fails on its own.
Each reader's cases are rows of one table test, each row reported on its own (subTest); a case with a setup of its
own keeps a test of its own.
"""
import builtins
import contextlib
import copy
import datetime as dt
import gc
import io
import json
import os
import random
import subprocess
import sys
import tempfile
import time
import tracemalloc
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import (HOUR, MIN, NOW, RUNNER_KEYS, USER_TURN, CollectEndToEndCase,  # noqa: E402
                          ReadOnlyHerdr, append_text, iso, job, queue_class, seed_messages, silent_lane_fixture,
                          write_jsonl, write_manifest)


# The build queue's environment knobs; a queue test clears them (clear_queue_env) so the shell never leaks in.
QUEUE_ENV = ("CODETEAM_QUEUE_DIR", "CODETEAM_QUEUE_CONF", "CODETEAM_BUILD_BUDGET", "CODETEAM_BUILDQ_STALE",
             "CODETEAM_BUILDQ_LOAD_FILE")
# queue.toml in the layout zone/docs/INTERFACE.md gives. budget, load_max and swap_max are top-level keys the deck
# must ignore: the runner's state carries them, not the config.
QUEUE_TOML = """budget = 6
load_max = 36
swap_max = 0.9
retention_hours = 24

[classes.full]
guaranteed = 1
ceiling = 1

[classes.post]
guaranteed = 1
ceiling = 2

[classes.pre]
guaranteed = 1
ceiling = 2

[classes.dev]
guaranteed = 1
ceiling = 0
"""
# What read_queue_config gives when queue.toml says nothing: zone's defaults (INTERFACE.md, "queue.toml").
ZONE_DEFAULTS = {"retention_hours": 24,
                 "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                             "pre": {"guaranteed": 1, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}}
# A ps listing in which the build queue's runner (pid 111) is alive.
PS_RUNNER = "  111 00:10 codeteam-buildq\n"
# A table row's file content that is a folder where the reader expects a file.
DIR = object()


def epoch(text):
    return dt.datetime.fromisoformat(text).timestamp()


def put_job(queue, name, row):
    """Writes row as <name>.json under queue, as the runner does. The deck only reads it."""
    queue.mkdir(parents=True, exist_ok=True)
    path = queue / f"{name}.json"
    path.write_text(json.dumps(row))
    return path


def put_file(path, content):
    """A table row's file: text, bytes, or DIR for a folder in its place."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if content is DIR:
        path.mkdir()
    elif isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content)
    return path


def tickets(rows):
    return [r["ticket"] for r in rows]


def clear_queue_env(test):
    """Removes the build queue's environment knobs for the test's span (patch.dict restores os.environ after it)."""
    patcher = patch.dict(os.environ)
    patcher.start()
    test.addCleanup(patcher.stop)
    for key in QUEUE_ENV:
        os.environ.pop(key, None)


def assert_same(test, got, want):
    """assertEqual, and identity for each True, False or None in want: 1 is not True, 0 is not False."""
    test.assertEqual(got, want)
    if want is None or isinstance(want, bool):
        test.assertIs(got, want)
    elif isinstance(want, dict):
        for key, value in want.items():
            if value is None or isinstance(value, bool):
                test.assertIs(got[key], value, key)


RUNNER_FIELDS = {"pid": 111, "beat": NOW - 5, "budget": 6, "used": 1.5, "load": 2.0, "load_max": 36, "swap": 0.1,
                 "swap_max": 0.9, "load_hold": False, "swap_hold": False}


def write_runner(path, **fields):
    """queue-runner.json as the runner writes it (RUNNER_FIELDS, with the given fields replaced)."""
    path.write_text(json.dumps({**RUNNER_FIELDS, **fields}))
    return path


class Unvisited(dict):
    """A record or block recent_tools must never look at: any read of it fails the test."""

    def get(self, key, default=None):
        raise AssertionError(f"visited older item: {key}")


def tool_use(name, tool_input=None):
    return {"type": "assistant",
            "message": {"content": [{"type": "tool_use", "name": name, "input": tool_input or {}}]}}


BOUNDARY = {"type": "system", "subtype": "compact_boundary"}


class CollectTests(unittest.TestCase):
    """collect.py: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _mail(self):
        from codeteam2.store import Store
        path = self.root / "mail" / "messages.db"
        store = Store(path)
        self.addCleanup(store.db.close)
        return path, seed_messages(store), store

    def test_read_ps_skips_the_header_and_bad_lines_and_reads_mm_ss_hh_mm_ss_and_days(self):
        ps = self.c.read_ps(
            "  PID     ELAPSED ARGS\n"
            " 1201       05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
            " 1202  1-02:00:00 /bin/zsh -l\n"
            " 1203    01:02:03 sleep 1\n"
            " 1204  2-03:04:05 sleep 2\n"
            " nonsense here\n")
        self.assertEqual({pid: (p["etime_s"], p["args"]) for pid, p in ps.items()},
                         {1201: (330, "cargo build --manifest-path /a/wt/Cargo.toml"), 1202: (93600, "/bin/zsh -l"),
                          1203: (3723, "sleep 1"), 1204: (183845, "sleep 2")})

    def test_build_procs(self):
        rows = [
            ("the worktree path and not a longer name",
             "  PID ELAPSED ARGS\n"
             " 1201 05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
             " 1202 00:10 rustc --crate-name x /a/wt2/src/lib.rs\n"
             " 1203 02:00 make -C /a/wt\n"
             " 1204 01:00 cargo test /a/wt --release\n",
             {1201: 330, 1203: 120, 1204: 60}),
            ("tail and less only name the worktree",
             "  PID ELAPSED ARGS\n"
             " 3001 13:00 tail -f /a/wt/log\n"
             " 3002 13:00 less /a/wt/x\n"
             " 3003 02:00 cargo build --manifest-path /a/wt/Cargo.toml\n"
             " 3004 02:00 make -C /a/wt\n",
             {3003: 120, 3004: 120}),
        ]
        for name, text, want in rows:
            with self.subTest(name):
                procs = self.c.build_procs(self.c.read_ps(text), "/a/wt")
                self.assertEqual({p["pid"]: p["etime_s"] for p in procs}, want)

    def test_tail_records(self):
        path = self.root / "log.jsonl"
        lines = [json.dumps({"i": i, "pad": "x" * 40}) for i in range(10)]
        path.write_text("\n".join(lines) + "\n")
        with self.subTest("the partial first line is dropped"):
            # A window that starts 5 bytes before the start of record 7: the cut record 6 is dropped.
            window = sum(len(x) + 1 for x in lines[7:]) + 5
            self.assertEqual([r["i"] for r in self.c.tail_records(path, nbytes=window)], [7, 8, 9])
        with self.subTest("unreadable"):
            self.assertEqual(self.c.tail_records(self.root / "missing.jsonl"), [])

    def test_team_flags(self):
        heartbeat = str(int(NOW - 10))
        rows = [
            ("up", {"v2/up": ""}, "state", "up"),
            ("down", {"v2/down": ""}, "state", "down"),
            ("halted", {"v2/up": "", "HALTED": ""}, "state", "HALTED"),
            ("unknown", {}, "state", "?"),
            ("the heartbeat's age", {"v2/up": "", "v2/heartbeat": heartbeat}, "heartbeat_age_s", 10),
            ("no heartbeat", {"v2/up": ""}, "heartbeat_age_s", None),
        ]
        for i, (name, files, key, want) in enumerate(rows):
            home = self.root / f"team-{i}" / "team"
            home.mkdir(parents=True)
            for rel, text in files.items():
                put_file(home / rel, text)
            with self.subTest(name):
                assert_same(self, self.c.team_flags(home, NOW)[key], want)

    def test_transcript_path(self):
        """The recorded file when it is the session's transcript, else the projects folders; never writes rec."""
        rows = [
            ("the recorded file is the session transcript", ["elsewhere/s1.jsonl"],
             {"sid": "s1", "transcript": "elsewhere/s1.jsonl"}, "elsewhere/s1.jsonl"),
            ("a recorded file named for another session", ["elsewhere/other.jsonl", "projects/proj/s1.jsonl"],
             {"sid": "s1", "transcript": "elsewhere/other.jsonl"}, "projects/proj/s1.jsonl"),
            ("the projects folders", ["projects/proj/s1.jsonl"], {"sid": "s1"}, "projects/proj/s1.jsonl"),
            ("no transcript", [], {"sid": "s9"}, None),
        ]
        for i, (name, files, rec, want) in enumerate(rows):
            root = self.root / f"row-{i}"
            for rel in files:
                put_file(root / rel, "{}\n")
            if "transcript" in rec:
                rec = {**rec, "transcript": str(root / rec["transcript"])}
            given = dict(rec)
            with self.subTest(name):
                got = self.c.transcript_path(rec, root / "projects")
                self.assertEqual(got and Path(got), want and root / want)
                self.assertEqual(rec, given)

    def test_incremental_messages_match_full_summary_through_changes_and_replacements(self):
        from codeteam2.store import Store

        path = self.root / "messages.db"
        store = Store(path)
        self.addCleanup(lambda: store.db.close())
        midnight = dt.datetime.fromtimestamp(NOW).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        ctx = SimpleNamespace(now=midnight + 2 * HOUR, cache=self.c.Cache())
        old = store.add("general", "sender", "REQUEST", "person", "old", "old waiting")
        store.db.execute("UPDATE messages SET ts=?, state='held' WHERE id=?", (iso(ctx.now - 72 * HOUR), old))
        offset = store.add("general", "sender", "REQUEST", "person", "offset", "offset waiting")
        offset_text = dt.datetime.fromtimestamp(ctx.now - 23 * HOUR, dt.timezone(-dt.timedelta(hours=23))) \
            .isoformat(timespec="seconds")
        store.db.execute("UPDATE messages SET ts=?, delivered_at=?, state='queued' WHERE id=?",
                         (offset_text, offset_text, offset))
        since = dt.datetime.fromtimestamp(min(midnight, ctx.now - 86400) - 3 * HOUR).strftime("%Y-%m-%dT%H:%M:%S")
        self.assertLess(offset_text, since)
        result = self.c._messages(ctx, path)
        self.assertEqual(result, self.c.read_messages(path, ctx.now))
        self.assertEqual((result["held"], result["queued"], sum(result["hourly"])), (1, 1, 0))
        store.db.execute("UPDATE messages SET state='dropped' WHERE id=?", (old,))
        ctx.now += MIN
        result = self.c._messages(ctx, path)
        self.assertEqual(result, self.c.read_messages(path, ctx.now))
        self.assertNotIn("old", result["by_target"])

        returning = store.add("general", "sender", "REQUEST", "person", "returning", "clock rewind")
        store.db.execute("UPDATE messages SET ts=?, delivered_at=?, state='delivered' WHERE id=?",
                         (iso(midnight - 25 * HOUR), iso(midnight - 25 * HOUR), returning))
        self.assertEqual(self.c._messages(ctx, path), self.c.read_messages(path, ctx.now))
        ctx.now = midnight - 2 * HOUR
        result = self.c._messages(ctx, path)
        self.assertEqual(result, self.c.read_messages(path, ctx.now))
        self.assertGreaterEqual(sum(result["hourly"]), 1)

        ctx.now = NOW - 10 * HOUR
        rng = random.Random(52733)
        ids = []
        for step in range(320):
            ctx.now += -4 * HOUR if step == 150 else 11 * MIN
            if step % 2 == 0 or not ids:
                kind = ("RUNTIME", "RULING", "REQUEST", "NOTE")[step % 8 // 2]
                mid = store.add("general", rng.choice(("alpha", "beta", "gamma")), kind,
                                rng.choice(("all", "ALL", "All", "person")),
                                rng.choice(("a", "b", "c")), f"message {step}\n  body")
                ids.append(mid)
                timestamp = ctx.now + rng.choice((-30 * HOUR, -27 * HOUR, -24 * HOUR, -HOUR, 0, HOUR))
                if step == 2:
                    text = "not-a-time"
                elif step % 4 == 0:
                    text = dt.datetime.fromtimestamp(timestamp, dt.timezone(dt.timedelta(hours=5, minutes=30))) \
                        .isoformat(timespec="seconds")
                else:
                    text = iso(timestamp)
                store.db.execute("UPDATE messages SET ts=? WHERE id=?", (text, mid))
            else:
                mid = rng.choice(ids)
                action = step % 10
                if action == 1:
                    store.mark(mid, "held")
                elif action == 3:
                    store.mark(mid, "queued")
                elif action == 5:
                    store.mark(mid, "dropped")
                elif action == 7:
                    store.db.execute("UPDATE messages SET state='delivered', delivered_at=? WHERE id=?",
                                     (iso(ctx.now - rng.randrange(0, 30 * HOUR)), mid))
                else:
                    store.db.execute("UPDATE messages SET state='delivered', delivered_at=NULL, ts=? WHERE id=?",
                                     (iso(ctx.now - rng.randrange(0, 30 * HOUR)), mid))
            self.assertEqual(self.c._messages(ctx, path), self.c.read_messages(path, ctx.now), f"step {step}")

        store.db.close()
        for step, count in (("replaced", 8), ("rows vanished", 1)):
            replacement = self.root / f"{count}.db"
            other = Store(replacement)
            for i in range(count):
                other.add("general", "replacement", "REQUEST", "all", "a", f"replacement {i}")
            other.db.close()
            os.replace(replacement, path)
            ctx.now += MIN
            self.assertEqual(self.c._messages(ctx, path), self.c.read_messages(path, ctx.now), step)

    def test_incremental_messages_cache_memory(self):
        """Old delivered rows are not retained, and rows inside the window are held compactly."""
        from codeteam2.store import Store

        for old_count, recent_count, limit in ((5000, 20, 200_000), (0, 2000, 2000 * 600)):
            path = self.root / f"memory-{old_count}-{recent_count}.db"
            store = Store(path)
            old, recent = iso(NOW - 72 * HOUR), iso(NOW - HOUR)
            store.db.execute("BEGIN")
            store.db.executemany(
                "INSERT INTO messages (ts, channel, sender, kind, recipient, target, body, state, delivered_at) "
                "VALUES (?, 'general', 'sender', 'REQUEST', 'person', 'target', 'body', 'delivered', ?)",
                [(old, old)] * old_count + [(recent, recent)] * recent_count)
            store.db.execute("COMMIT")
            store.db.close()
            ctx = SimpleNamespace(now=NOW, cache=self.c.Cache())

            # Separate tracing runs count the same returned summary in each; subtracting the oracle's retained
            # allocations isolates the cache overhead, including rows held beyond the newest 200.
            gc.collect()
            tracemalloc.start()
            try:
                expected = self.c.read_messages(path, NOW)
                gc.collect()
                baseline = tracemalloc.get_traced_memory()[0]
            finally:
                tracemalloc.stop()
            gc.collect()
            tracemalloc.start()
            try:
                result = self.c._messages(ctx, path)
                gc.collect()
                retained = tracemalloc.get_traced_memory()[0]
            finally:
                tracemalloc.stop()
            with self.subTest(old=old_count, recent=recent_count):
                self.assertEqual(result, expected)
                self.assertLess(retained - baseline, limit,
                                f"cache beyond summary: {retained - baseline} bytes; retained={retained}, "
                                f"baseline={baseline}, limit={limit}")

    def test_incremental_messages_parse_only_changed_rows_after_insert(self):
        from codeteam2.store import Store

        path = self.root / "messages.db"
        store = Store(path)
        self.addCleanup(store.db.close)
        for i in range(500):
            store.add("general", "sender", "REQUEST", "recipient", "target", f"message {i}")
        store.db.execute("UPDATE messages SET ts=?", (iso(NOW - HOUR),))
        ctx = SimpleNamespace(now=NOW, cache=self.c.Cache())
        self.c._messages(ctx, path)
        store.add("general", "sender", "REQUEST", "recipient", "target", "new message")
        ctx.now += MIN
        with patch.object(self.c, "_epoch", wraps=self.c._epoch) as parse:
            result = self.c._messages(ctx, path)
        self.assertLessEqual(parse.call_count, 20)
        self.assertEqual(result, self.c.read_messages(path, ctx.now))

    def test_incremental_messages_reuse_same_object_without_opening_unchanged_db(self):
        path, _, _ = self._mail()
        ctx = SimpleNamespace(now=NOW, cache=self.c.Cache())
        first = self.c._messages(ctx, path)
        ctx.now += 1
        with patch.object(self.c.sqlite3, "connect", side_effect=AssertionError("database opened")):
            second = self.c._messages(ctx, path)
        self.assertIs(second, first)

    def test_read_messages(self):
        """seed_messages' mail: the 29 h old message and the runtime command count nowhere."""
        path, ids, _ = self._mail()
        m = self.c.read_messages(path, NOW)

        def direct(m):
            text = next(r for r in m["last"] if r["id"] == ids["direct"])["text"]
            return len(text) <= 80, "\n" in text, text.startswith("line one line two")

        rows = [
            # Last hour: direct and broadcast; queued 110 min ago; held 150 min ago.
            ("hourly, oldest first", lambda m: m["hourly"], [0] * 21 + [1, 1, 2]),
            ("last hour", lambda m: m["last_hour"], 2),
            ("queued", lambda m: m["queued"], 1),
            ("held", lambda m: m["held"], 1),
            ("delivered today", lambda m: m["delivered_today"], 2),
            ("broadcasts today", lambda m: m["broadcasts_today"], 1),
            ("top sender", lambda m: list(m["top_senders"][0]), ["Orc", 2]),
            ("yesterday's sender is not a top sender", lambda m: "Old" in [n for n, _ in m["top_senders"]], False),
            ("the last ten, newest first", lambda m: [r["id"] for r in m["last"]],
             [ids[k] for k in ("broadcast", "direct", "queued", "held", "old")]),
            ("text cut to 80 on one line", direct, (True, False, True)),
            ("a: waiting, held, delivered today",
             lambda m: [m["by_target"]["a"][k] for k in ("waiting", "held", "delivered_today")], [1, 0, 0]),
            ("a: oldest waiting", lambda m: epoch(m["by_target"]["a"]["oldest_waiting_ts"]), NOW - 110 * MIN),
            ("b: waiting, held", lambda m: [m["by_target"]["b"][k] for k in ("waiting", "held")], [1, 1]),
            ("b: oldest waiting", lambda m: epoch(m["by_target"]["b"]["oldest_waiting_ts"]), NOW - 150 * MIN),
            ("orc: waiting, delivered today, oldest waiting",
             lambda m: [m["by_target"]["orc"][k] for k in ("waiting", "delivered_today", "oldest_waiting_ts")],
             [0, 2, None]),
        ]
        for name, get, want in rows:
            with self.subTest(name):
                self.assertEqual(get(m), want)

    def test_read_messages_moves_max_id_when_mail_arrives(self):
        path, _, store = self._mail()
        before = self.c.read_messages(path, NOW)["max_id"]
        store.add("general", "Orc", "REQUEST", "Coord-a", "a", "one more")
        self.assertGreater(self.c.read_messages(path, NOW)["max_id"], before)

    def test_reading_a_wal_database_with_no_wal_file_leaves_the_folder_as_it_was(self):
        path, _, store = self._mail()
        store.db.close()
        for suffix in ("-wal", "-shm"):
            Path(f"{path}{suffix}").unlink(missing_ok=True)
        before = sorted(os.listdir(path.parent))
        self.assertIsNotNone(self.c.read_messages(path, NOW))
        self.assertEqual(sorted(os.listdir(path.parent)), before)

    def test_read_messages_of_an_unreadable_or_missing_database_is_none_and_creates_nothing(self):
        for name, content in (("unreadable", b"not a database" * 200), ("missing", None)):
            path = self.root / name / "messages.db"
            path.parent.mkdir()
            if content is not None:
                path.write_bytes(content)
            with self.subTest(name):
                self.assertIsNone(self.c.read_messages(path, NOW))
                self.assertEqual(path.exists(), content is not None)

    def _metrics_row(self, sid, used, cost=1.0, ts=NOW - 60, top_level=True):
        raw = {"session_id": sid, "model": {"id": "claude-x"}, "effort": {"level": "high"},
               "context_window": {"used_percentage": used, "context_window_size": 1000000},
               "cost": {"total_cost_usd": cost},
               "prompt_cache": {"warm": True, "expires_at": NOW + 1200, "hit_ratio": 0.93}}
        row = {"ts": iso(ts), "cwd": "/t/repo-tessa", "raw": raw}
        if top_level:
            row["session_id"] = sid
        return row

    def test_read_metrics(self):
        m = self._metrics_row
        two_sessions = [m("s1", 42.5), m("s2", 99.0)]
        rows = [
            ("the last record of the session", [m("s1", 30.0, ts=NOW - 600), m("s1", 42.5, cost=3.25, ts=NOW - 60)],
             "s1", {"used_pct": 42.5, "window": 1000000, "cost_usd": 3.25, "cache_warm": True,
                    "cache_expires_at": NOW + 1200, "hit_ratio": 0.93, "model": "claude-x", "effort": "high"}),
            ("a later record of another session is ignored", two_sessions, "s1", {"used_pct": 42.5}),
            ("the other session's own record", two_sessions, "s2", {"used_pct": 99.0}),
            ("the session id inside raw", [m("s3", 12.0, top_level=False)], "s3", {"used_pct": 12.0}),
            ("the session has no record", [m("s1", 42.5)], "zz", None),
            ("no metrics file", None, "s1", None),
        ]
        for i, (name, records, sid, want) in enumerate(rows):
            path = self.root / f"repo-{i}.jsonl"
            if records is not None:
                write_jsonl(path, records)
            with self.subTest(name):
                got = self.c.read_metrics(path, sid)
                if want is None:
                    self.assertIsNone(got)
                else:
                    assert_same(self, {k: got[k] for k in want}, want)
                    self.assertIn("ts", got)

    def test_count_compactions(self):
        """Each row is a series of writes and appends, read after each; an int checks the count alone."""
        user = {"type": "user", "message": {"content": "hi"}}
        filler = {"type": "user", "message": {"content": "x" * 200}}
        rows = [
            ("the boundaries of a small transcript", False, [("write", [BOUNDARY, user, BOUNDARY], (2, False))]),
            # The boundary at the top is past the last 64 KB.
            ("only the tail of a large transcript", False,
             [("write", [BOUNDARY] + [filler] * 1500 + [BOUNDARY], (1, True))]),
            ("only the boundaries appended since the last read", True,
             [("write", [BOUNDARY, USER_TURN, BOUNDARY], (2, False)), ("append", [USER_TURN, BOUNDARY, BOUNDARY], 4),
              ("append", [USER_TURN], 4)]),
            ("an unfinished last line is held back until it is completed", True,
             [("write", [BOUNDARY], 1), ("append", json.dumps(BOUNDARY)[:-1], 1), ("append", "}\n", 2)]),
            ("a shrunk file is read from the start again", True,
             [("write", [BOUNDARY, USER_TURN, BOUNDARY, USER_TURN, BOUNDARY], 3), ("write", [BOUNDARY], (1, False))]),
        ]
        for i, (name, cached, steps) in enumerate(rows):
            path = self.root / f"t-{i}.jsonl"
            cache = self.c.Cache()
            with self.subTest(name):
                for op, given, want in steps:
                    text = given if isinstance(given, str) else "".join(json.dumps(r) + "\n" for r in given)
                    if op == "write":
                        path.write_text(text)
                    else:
                        append_text(path, text)
                    got = self.c.count_compactions(path, cache) if cached else self.c.count_compactions(path)
                    self.assertEqual(got if isinstance(want, tuple) else got[0], want)

    def test_recent_tools(self):
        """The last n tool uses, each with the first 60 characters of its input; older items are never read."""
        last_two = [{"name": "Read", "summary": "/tmp/a"}, {"name": "Bash", "summary": "pwd"}]
        rows = [
            ("the last n tool uses", [tool_use(f"t{i}") for i in range(7)] + [{"type": "user",
                                                                              "message": {"content": "ok"}}], 5,
             [{"name": f"t{i}", "summary": ""} for i in range(2, 7)]),
            ("the summary is the first 60 characters of the input",
             [tool_use("Bash", {"command": "c" * 100}), tool_use("Read", {"file_path": "/a/b.py"}), tool_use("Glob")],
             5, [{"name": "Bash", "summary": "c" * 60}, {"name": "Read", "summary": "/a/b.py"},
                 {"name": "Glob", "summary": ""}]),
            # A full walk reaches these sentinels even if it slices the same last two calls afterward.
            ("stops before an older record",
             [Unvisited(type="assistant"), tool_use("Read", {"file_path": "/tmp/a"}),
              tool_use("Bash", {"command": "pwd"})],
             2, last_two),
            ("stops before an older block",
             [{"type": "assistant", "message": {"content": [
                 Unvisited(type="tool_use"),
                 {"type": "tool_use", "name": "Read", "input": {"file_path": "/tmp/a"}},
                 {"type": "tool_use", "name": "Bash", "input": {"command": "pwd"}}]}}],
             2, last_two),
        ]
        for name, records, n, want in rows:
            with self.subTest(name):
                self.assertEqual(self.c.recent_tools(records, n=n), want)

    def test_recent_tools_matches_full_walk_for_seeded_records_and_limits(self):
        rng = random.Random(7129)
        keys = ("command", "file_path", "description", "pattern")
        for _ in range(100):
            records = []
            for i in range(rng.randrange(30)):
                blocks = []
                for j in range(rng.randrange(6)):
                    given = {key: rng.choice(("", f"{key}-{i}-{j}" * 8, 42))
                             for key in keys if rng.choice((True, False))}
                    blocks.append(rng.choice((None, "not a block", {"type": "text"},
                                              {"type": "tool_use", "name": f"t{i}-{j}", "input": given},
                                              {"type": "tool_use", "name": f"empty{i}-{j}"})))
                content = rng.choice((blocks, blocks, "not a list", None))
                records.append({"type": rng.choice(("assistant", "assistant", "user", "system")),
                                "message": {"content": content}})
            calls = []
            for rec in records:
                content = rec["message"]["content"]
                for block in content if rec["type"] == "assistant" and isinstance(content, list) else ():
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        given = block.get("input") or {}
                        calls.append({"name": block.get("name"), "summary": next(
                            (str(given[k])[:60] for k in keys if given.get(k)), "")})
            for n in (-3, -1, 0, 1, 2, 5, 12, 50):
                with self.subTest(n=n):
                    self.assertEqual(self.c.recent_tools(records, n), calls[-n:])

    def _subagents(self):
        sdir = self.root / "sid-1"
        sub = sdir / "subagents"
        sub.mkdir(parents=True)
        user = {"type": "user", "timestamp": iso(NOW - 900), "message": {"content": "work"}}
        tool = {"type": "assistant", "message": {
            "content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}],
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 5,
                      "output_tokens": 7}}}
        text = {"type": "assistant", "message": {"content": [{"type": "text", "text": "all green"}]}}

        def agent(name, meta, rows, mtime):
            (sub / f"agent-{name}.meta.json").write_text(json.dumps(meta))
            path = sub / f"agent-{name}.jsonl"
            write_jsonl(path, rows)
            os.utime(path, (mtime, mtime))

        agent("a1", {"agentType": "coder", "description": "port the parser", "spawnDepth": 2,
                     "parentAgentId": None, "finished": False, "inheritedWorktreePath": "/t/wt-a"},
              [user, tool], NOW - 30)
        agent("b2", {"agentType": "test-runner", "description": "run the tests", "parentAgentId": "a1",
                     "finished": False}, [user, text], NOW - 40)
        agent("c3", {"agentType": "reviewer", "description": "review", "spawnDepth": 1, "parentAgentId": None,
                     "finished": True}, [text], NOW - 100)
        agent("d4", {"agentType": "reviewer", "description": "old", "finished": True}, [text], NOW - 30000)
        agent("e5", {"agentType": "coder", "description": "stale", "finished": False}, [user], NOW - 30000)
        return sdir

    def test_read_subagents(self):
        """Running agents and recently finished ones (d4 finished and e5 went silent 30000 s ago)."""
        got = {a["id"]: a for a in self.c.read_subagents(self._subagents(), NOW)}
        self.assertEqual(set(got), {"a1", "b2", "c3"})
        rows = [
            ("a running agent's fields", "a1",
             {"type": "coder", "description": "port the parser", "depth": 2, "parent": None, "finished": False,
              "worktree": "/t/wt-a", "last_write": NOW - 30, "last_state": "in-turn", "tokens": 122}),
            ("an ended turn, and depth and parent defaulted", "b2",
             {"last_state": "ended", "depth": 1, "parent": "a1", "worktree": None}),
            ("a finished agent's write time", "c3", {"finished": True, "last_write": NOW - 100}),
        ]
        for name, agent_id, want in rows:
            with self.subTest(name):
                assert_same(self, {k: got[agent_id][k] for k in want}, want)

    def test_git_dir(self):
        rows = [("a .git folder", "dir"), ("a .git file", "file"), ("no git", None)]
        for name, kind in rows:
            wt = self.root / name.replace(" ", "-")
            wt.mkdir()
            real = self.root / "main" / ".git" / "worktrees" / wt.name
            if kind == "dir":
                (wt / ".git").mkdir()
            elif kind == "file":
                (wt / ".git").write_text(f"gitdir: {real}\n")
            with self.subTest(name):
                got = self.c.git_dir(wt)
                if kind == "dir":
                    self.assertEqual(Path(got), wt / ".git")
                elif kind == "file":
                    # git_dir resolves symlinks (macOS temp folders live under /private/var): compare resolved paths
                    self.assertEqual(Path(got).resolve(), real.resolve())
                else:
                    self.assertIsNone(got)

    def test_read_holder(self):
        """A live pid is held, a dead one free, and a file it cannot read "?"; the file is never changed."""
        lock = json.dumps({"pid": 4242, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt", "tool": "cargo",
                           "since": int(NOW - 90)})
        rows = [
            ("a live pid is held with its fields", lock, {4242},
             {"state": "held", "pid": 4242, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt",
              "tool": "cargo", "since": int(NOW - 90)}),
            ("a dead pid is free", lock, set(), {"state": "free"}),
            ("empty", "", {4242}, {"state": "?"}),
            ("old format", "4242 cargo build\n", {4242}, {"state": "?"}),
            ("unreadable", DIR, {4242}, {"state": "?"}),
        ]
        for i, (name, content, alive, want) in enumerate(rows):
            path = put_file(self.root / f"holder-{i}", content)
            if content is not DIR:
                os.utime(path, (NOW - 90, NOW - 90))
                before = (path.read_bytes(), path.stat().st_mtime_ns)
            with self.subTest(name):
                got = self.c.read_holder(path, alive)
                self.assertEqual({k: got[k] for k in want}, want)
                if content is not DIR:
                    self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)

    def test_read_warm(self):
        rows = [
            ("no lock", None, None, {777}, None),
            ("a live holder is held with its elapsed time", "lock", None, {777}, {"state": "held", "elapsed_s": 100}),
            ("a dead holder", "lock", None, set(), None),
            ("empty and older than 840 seconds", "", NOW - 900, set(), None),
            ("empty and newer than 840 seconds", "", NOW - 60, set(), {"state": "?"}),
        ]
        for i, (name, text, mtime, alive, want) in enumerate(rows):
            wt = self.root / f"wt-{i}"
            (wt / ".git").mkdir(parents=True)
            if text is not None:
                path = wt / ".git" / "codeteam-warm.lock"
                path.write_text(text if text != "lock" else json.dumps(
                    {"pid": 777, "team": "tessa", "session": None, "worktree": str(wt), "tool": "warm",
                     "since": int(NOW - 100)}))
                if mtime is not None:
                    os.utime(path, (mtime, mtime))
            with self.subTest(name):
                got = self.c.read_warm(wt, alive, NOW)
                if want is None:
                    self.assertIsNone(got)
                else:
                    self.assertEqual({k: got[k] for k in want}, want)


# The read_job fields a row may miss when the file does not give them; every other field is always there.
OPTIONAL_JOB_FIELDS = ("position", "hold", "kind")
# What read_job never keeps: the job's environment and command (with their marker values), and unlisted fields.
HIDDEN_JOB_WORDS = ("env", "command", "zone_extra", "env-marker-4417", "cmd-marker-9021")


def read_job_rows():
    """(name, file stem, file content, the fields read_job gives or None)."""
    rows = [(f"state {s}", "t1", job("t1", state=s), {"state": s}) for s in ("queued", "running", "done", "broken")]
    rows += [(f"class {c}", "t1", job("t1", cls=c), {"class": c}) for c in ("full", "post", "pre", "dev")]
    rows.append(("the listed fields, and never env or command", "t1", job(
        "t1", cls="post", state="running", kind="run", key="k1", worktree="/t/wt", team="tessa", session="Coord-a",
        submitted=NOW - 300, started=NOW - 60, pid=111, cost=2.5, estimated_start=None,
        env={"ZONE_TOKEN": "env-marker-4417"}, command="make zone-test-one DIR=cmd-marker-9021",
        zone_extra="not listed"),
        {"ticket": "t1", "class": "post", "key": "k1", "worktree": "/t/wt", "team": "tessa", "session": "Coord-a",
         "submitted": NOW - 300, "started": NOW - 60, "pid": 111, "state": "running", "cost": 2.5, "kind": "run"}))
    for name, stem, content in (("an unknown state", "state", job("t1", state="stuck")),
                                ("an unknown class", "class", job("t1", cls="gold")), ("a list", "list", b"[1, 2]"),
                                ("empty", "empty", b""), ("half written", "half", b'{"ticket": "t1", "sta'),
                                ("unreadable bytes", "latin", b"\xff\xfe\x00{"), ("a folder", "x", DIR),
                                ("nested too deep to parse", "deep", b"[" * 200000)):
        rows.append((name, stem, content, None))
    for field, value in (("started", "soon"), ("submitted", True), ("cost", "2.5"), ("estimated_start", False),
                         ("pid", True), ("pid", "4242")):
        rows.append((f"{field}={value!r} is not a number", "t1", job("t1", state="running", **{field: value}),
                     {field: None}))
    rows.append(("position, hold and kind are copied", "t1", job("t1", position=2, hold="warm", kind="slot"),
                 {"position": 2, "hold": "warm", "kind": "slot"}))
    for field, value in (("position", True), ("position", "2"), ("position", 1.5), ("hold", True),
                         ("hold", ["warm"]), ("kind", 5)):
        rows.append((f"{field}={value!r} is the wrong type", "t1", job("t1", **{field: value}), {field: None}))
    for row in ({"class": "full", "state": "queued"}, {"ticket": 5, "class": "full", "state": "queued"}):
        rows.append((f"the ticket from the file name: {row}", "t7", row, {"ticket": "t7"}))
    return rows


def read_queue_rows():
    """Each row: its files under the queue folder (a dict is a job file <name>.json; text, bytes or DIR a file of
    that exact name), what to read from read_queue's result (get) and its value (want). Optional: alive (default
    {111}), config (queue.toml's text), runner (queue-runner.json's fields), missing (no queue folder)."""
    def full(got):
        return queue_class(got, "full")

    return [
        dict(name="queued jobs follow the position the file gives, which is passed through",
             files={"t-late": job("t-late", submitted=NOW - 10, position=1),
                    "t-early": job("t-early", submitted=NOW - 300, position=5)},
             get=lambda got: [(q["ticket"], q["position"], q["waiting_s"]) for q in full(got)["queued"]],
             want=[("t-late", 1, 10), ("t-early", 5, 300)]),
        dict(name="no position goes after the positioned, then submit time, then ticket",
             files={"p2": job("p2", submitted=None, position=2), "p1": job("p1", submitted=NOW - 10, position=1),
                    "n-b": job("n-b", submitted=NOW - 50), "n-a": job("n-a", submitted=NOW - 50),
                    "n-z": job("n-z", submitted=None)},
             get=lambda got: [(q["ticket"], q["position"], q["waiting_s"]) for q in full(got)["queued"]],
             want=[("p1", 1, 10), ("p2", 2, None), ("n-a", None, 50), ("n-b", None, 50), ("n-z", None, None)]),
        dict(name="running jobs give how long they have run, oldest start first",
             files={"r-new": job("r-new", state="running", started=NOW - 60, pid=111),
                    "r-old": job("r-old", state="running", started=NOW - 600, pid=111),
                    "r-none": job("r-none", state="running", pid=111)},
             get=lambda got: [(r["ticket"], r["running_s"]) for r in full(got)["running"]],
             want=[("r-old", 600), ("r-new", 60), ("r-none", None)]),
        dict(name="a running job whose pid is not alive is flagged",
             files={"r-dead": job("r-dead", state="running", started=NOW - 60, pid=4242)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=False),
        dict(name="a running job whose pid is alive",
             files={"r-live": job("r-live", state="running", started=NOW - 30, pid=111)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=True),
        dict(name="a running job with no pid is not alive",
             files={"r1": job("r1", state="running", started=NOW - 60)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=False),
        dict(name="pid_alive is None when the process list is unknown", alive=None,
             files={"r1": job("r1", state="running", started=NOW - 60, pid=111)},
             get=lambda got: full(got)["running"][0]["pid_alive"], want=None),
        dict(name="estimated_start is shown as the file says, null or set",
             files={"q-null": job("q-null", submitted=NOW - 60, estimated_start=None),
                    "q-set": job("q-set", submitted=NOW - 30, estimated_start=NOW + 300)},
             get=lambda got: {q["ticket"]: q["estimated_start"] for q in full(got)["queued"]},
             want={"q-null": None, "q-set": NOW + 300}),
        dict(name="the classes come in full, post, pre, dev order whatever the files say",
             files={"d1": job("d1", cls="dev", submitted=NOW - 10), "p1": job("p1", cls="pre", submitted=NOW - 10)},
             get=lambda got: ([c["class"] for c in got["classes"]], tickets(queue_class(got, "dev")["queued"])),
             want=(["full", "post", "pre", "dev"], ["d1"])),
        dict(name="guaranteed and ceiling come from queue.toml and a dev ceiling of zero is kept", files={},
             get=lambda got: [(c.get("guaranteed"), c.get("ceiling")) for c in got["classes"]],
             want=[(1, 1), (1, 2), (1, 2), (1, 0)]),
        dict(name="unreadable, empty and half-written files are unknown; temporary, lock and log names are skipped",
             files={"t1": job("t1", submitted=NOW - 60),
                    ".t9": job("t9", submitted=NOW - 60),          # a dotfile: skipped, not counted
                    ".t8.json.tmp": "{",                           # the runner's temporary file: ignored
                    "t5.json.tmp": "{",                            # a *.tmp name: ignored
                    ".lock": "", ".runner.lock": "",
                    "x.log": "a run job's output",                 # not *.json: ignored
                    "empty.json": "", "half.json": '{"ticket": "t2", "sta', "latin.json": b"\xff\xfe\x00",
                    "list.json": "[1, 2]", "stuck.json": json.dumps(job("t3", state="stuck")), "x.json": DIR},
             get=lambda got: (got["unknown"], tickets(full(got)["queued"])), want=(6, ["t1"])),
        dict(name="a job file nested too deep to parse is unknown and never raises",
             files={"x.json": "[" * 200000}, get=lambda got: got["unknown"], want=1),
        dict(name="waits count only jobs started in the last 24 hours",
             files={"d1": job("d1", state="done", submitted=NOW - 1000, started=NOW - 700, finished=NOW - 650),
                    "d2": job("d2", state="done", submitted=NOW - 2000, started=NOW - 1100, finished=NOW - 1000),
                    "d-old": job("d-old", state="done", submitted=NOW - 25 * HOUR - 600, started=NOW - 25 * HOUR,
                                 finished=NOW - 25 * HOUR + 60)},
             get=lambda got: (full(got)["waits"], full(got)["running"], full(got)["queued"]),
             want=({"n": 2, "median_s": 600, "max_s": 900, "window_h": 24}, [], [])),
        dict(name="waits are kept per class",
             files={"p1": job("p1", cls="post", state="done", submitted=NOW - 160, started=NOW - 100)},
             get=lambda got: (queue_class(got, "post")["waits"], full(got)["waits"]["n"]),
             want=({"n": 1, "median_s": 60, "max_s": 60, "window_h": 24}, 0)),
        dict(name="a class with no waits has no median or max", files={},
             get=lambda got: queue_class(got, "dev")["waits"],
             want={"n": 0, "median_s": None, "max_s": None, "window_h": 24}),
        dict(name="a running job counts its wait once it has started",
             files={"r1": job("r1", state="running", submitted=NOW - 400, started=NOW - 100, pid=111)},
             get=lambda got: full(got)["waits"]["median_s"], want=300),
        dict(name="broken counts the broken jobs finished inside the window",
             files={"b1": job("b1", state="broken", finished=NOW - 600),
                    "b2": job("b2", state="broken", finished=NOW - 25 * HOUR)},
             get=lambda got: full(got)["broken"], want=1),
        dict(name="a shorter retention narrows the waits and broken window and says so",
             config="retention_hours = 6\n",
             files={"d-in": job("d-in", state="done", submitted=NOW - 2 * HOUR - 300, started=NOW - 2 * HOUR,
                                finished=NOW - 2 * HOUR + 60),
                    "d-out": job("d-out", state="done", submitted=NOW - 10 * HOUR - 100, started=NOW - 10 * HOUR,
                                 finished=NOW - 10 * HOUR + 60),
                    "b-in": job("b-in", state="broken", finished=NOW - 5 * HOUR),
                    "b-out": job("b-out", state="broken", finished=NOW - 7 * HOUR)},
             get=lambda got: (full(got)["waits"], full(got)["broken"]),
             want=({"n": 1, "median_s": 300, "max_s": 300, "window_h": 6}, 1)),
        dict(name="held counts the queued jobs of each class by their hold",
             files={"q1": job("q1", submitted=NOW - 50, position=1, hold="warm"),
                    "q2": job("q2", submitted=NOW - 40, position=2, hold="warm"),
                    "q3": job("q3", submitted=NOW - 30, position=3, hold="load"),
                    "q4": job("q4", submitted=NOW - 20, position=4, hold="swap"),
                    "q5": job("q5", submitted=NOW - 10, position=5, hold=None),
                    "p1": job("p1", cls="post", submitted=NOW - 10, position=1)},
             get=lambda got: (full(got)["held"], queue_class(got, "post")["held"]),
             want=({"warm": 2, "load": 1, "swap": 1}, {"warm": 0, "load": 0, "swap": 0})),
        dict(name="the runner state comes from the runner file, and no budget in use or guard of its own",
             files={}, runner={"budget": 8, "used": 4.0},
             get=lambda got: (set(got), (got["runner"]["state"], got["runner"]["budget"], got["runner"]["used"])),
             want=({"state", "unknown", "runner", "classes"}, ("live", 8, 4.0))),
        dict(name="with no runner file the runner is none and queue.toml gives no budget for it", files={},
             get=lambda got: got["runner"], want={**{k: None for k in RUNNER_KEYS}, "state": "none"}),
        dict(name="an existing queue folder is state ok", files={}, get=lambda got: got["state"], want="ok"),
        dict(name="a missing queue folder is state ? with four empty classes", files={}, missing=True, alive=set(),
             get=lambda got: (got["state"], [(c["class"], c["running"], c["queued"]) for c in got["classes"]]),
             want=("?", [("full", [], []), ("post", [], []), ("pre", [], []), ("dev", [], [])])),
    ]


class QueueReadTests(unittest.TestCase):
    """read_job and read_queue over job files and a queue.toml written as fixtures. The deck only reads: a job file is
    never changed (QueueCollectTests.test_the_deck_never_writes_under_run), and one it cannot read is counted as
    unknown, never raised."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        clear_queue_env(self)

    def test_read_job(self):
        queue = self.root / "queue"
        queue.mkdir()
        for name, stem, content, want in read_job_rows():
            path = queue / f"{stem}.json"
            if isinstance(content, dict):
                content = json.dumps(content)
            if path.is_dir():
                path.rmdir()
            put_file(path, content)
            with self.subTest(name):
                got = self.c.read_job(path)
                if want is None:
                    self.assertIsNone(got)
                    continue
                assert_same(self, {k: got.get(k) if k in OPTIONAL_JOB_FIELDS else got[k] for k in want}, want)
                for word in HIDDEN_JOB_WORDS:
                    self.assertNotIn(word, json.dumps(got))

    def test_read_queue(self):
        for i, row in enumerate(read_queue_rows()):
            run = self.root / f"run-{i}"
            queue = run / "queue"
            queue.mkdir(parents=True)
            (run / "queue.toml").write_text(row.get("config", QUEUE_TOML))
            for name, content in row["files"].items():
                if isinstance(content, dict):
                    put_job(queue, name, content)
                else:
                    put_file(queue / name, content)
            if "runner" in row:
                write_runner(run / "queue-runner.json", **row["runner"])
            with self.subTest(row["name"]):
                got = self.c.read_queue(run / "nope" if row.get("missing") else queue, run / "queue.toml",
                                        row.get("alive", frozenset({111})), NOW)
                assert_same(self, row["get"](got), row["want"])


def queue_config(retention=24, **classes):
    """ZONE_DEFAULTS with the given retention and class limits changed."""
    config = copy.deepcopy(ZONE_DEFAULTS)
    config["retention_hours"] = retention
    for name, limits in classes.items():
        config["classes"][name].update(limits)
    return config


class QueueConfigTests(unittest.TestCase):
    """read_queue_config mirrors the runner's load_config, key by key, with zone's defaults: a missing, malformed,
    partial or wrong-typed queue.toml gives the default for what it does not say, and nothing raises."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        clear_queue_env(self)

    def test_read_queue_config(self):
        big = "1" + "0" * 400
        rows = [
            ("the layout is read as INTERFACE gives it", QUEUE_TOML, {
                "retention_hours": 24,
                "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                            "pre": {"guaranteed": 1, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}}),
            ("missing", None, ZONE_DEFAULTS),
            ("malformed", "retention_hours = [\n[classes\n", ZONE_DEFAULTS),
            ("a folder", DIR, ZONE_DEFAULTS),
            ("unreadable bytes", b"\xff\xfe\x00", ZONE_DEFAULTS),
            ("top-level budget, load and swap are not read",
             "budget = 99\nload_max = 3\nswap_max = 0.5\nslot_cost = 4\n", ZONE_DEFAULTS),
            ("partial: what it says and defaults for the rest", "retention_hours = 6\n[classes.pre]\nguaranteed = 2\n",
             queue_config(6, pre={"guaranteed": 2})),
            ("a wrong-typed value gives its default key by key",
             'retention_hours = "soon"\n[classes.full]\nguaranteed = "one"\n[classes.post]\nceiling = [2]\n'
             '[classes.dev]\nceiling = "many"\n', ZONE_DEFAULTS),
            ("a numeric string is read as the runner reads it",
             'retention_hours = "6"\n[classes.pre]\nguaranteed = "2"\n', queue_config(6.0, pre={"guaranteed": 2})),
            ("true is read as one as the runner reads it", "retention_hours = true\n", queue_config(1.0)),
            ("a whole number too big for a float gives its default",
             f"retention_hours = {big}\n[classes.post]\nceiling = {big}\n", ZONE_DEFAULTS),
            ("a nan or infinite value gives its default",
             "retention_hours = inf\n[classes.full]\nceiling = nan\n[classes.pre]\nguaranteed = -inf\n", ZONE_DEFAULTS),
            ("non-table classes gives the class defaults and keeps the retention", "retention_hours = 6\nclasses = 3\n",
             queue_config(6)),
            ("a non-table class entry gives that class its defaults",
             '[classes]\nfull = 3\npost = "x"\n[classes.pre]\nguaranteed = 2\n', queue_config(pre={"guaranteed": 2})),
        ]
        for i, (name, content, want) in enumerate(rows):
            path = self.root / f"queue-{i}.toml"
            if content is not None:
                put_file(path, content)
            with self.subTest(name):
                self.assertEqual(self.c.read_queue_config(path), want)


# read_runner of a live runner (RUNNER_FIELDS, read 5 s after its beat).
LIVE = {"state": "live", "pid": 111, "beat_age_s": 5, "budget": 6, "used": 1.5, "load": 2.0, "load_max": 36,
        "swap": 0.1, "swap_max": 0.9, "load_hold": False, "swap_hold": False}
TEAMS = {"moot": {"running": 8, "waiting": 3}, "-": {"running": 0, "waiting": 1}}


def unread(state, beat_age_s):
    """read_runner when the deck takes no numbers: every number and hold None (the deck invents nothing), pid not
    compared."""
    return {**{k: None for k in RUNNER_KEYS - {"state", "pid"}}, "state": state, "beat_age_s": beat_age_s}


class QueueRunnerTests(unittest.TestCase):
    """read_runner over queue-runner.json: live, stale or none, and the files that read as "?". The deck only reads
    the runner's state: no byte, mtime or folder entry changes, and no lock is taken or created."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name) / "run"
        self.run.mkdir()
        self.path = self.run / "queue-runner.json"
        clear_queue_env(self)

    def test_read_runner(self):
        """A dict is the runner's fields over RUNNER_FIELDS; text or DIR the file as it is; None no file. A want
        without pid is compared without it."""
        rows = [
            ("a fresh beat from a live pid gives its pid, numbers and holds", {}, {111}, {}, LIVE),
            ("a live runner keeps its valid teams", {"teams": TEAMS}, {111}, {}, {**LIVE, "teams": TEAMS}),
            ("a beat of exactly 60 seconds is live", {"beat": NOW - 60}, {111}, {}, {**LIVE, "beat_age_s": 60}),
            ("an older beat is stale with no numbers or holds but the beat age", {"beat": NOW - 61}, {111}, {},
             unread("stale", 61)),
            ("a stale runner discards its teams", {"beat": NOW - 61, "teams": TEAMS}, {111}, {}, unread("stale", 61)),
            ("15 seconds is live by default", {"beat": NOW - 15}, {111}, {}, {**LIVE, "beat_age_s": 15}),
            ("CODETEAM_BUILDQ_STALE sets the age a beat may reach", {"beat": NOW - 15}, {111},
             {"CODETEAM_BUILDQ_STALE": "10"}, unread("stale", 15)),
            ("a pid not in alive_pids is stale even with a fresh beat", {}, {222}, {}, unread("stale", 5)),
            ("alive_pids None skips the pid test", {"pid": 4242}, None, {}, {**LIVE, "pid": 4242}),
            ("no runner file is none with nothing else", None, {111}, {},
             {**{k: None for k in RUNNER_KEYS}, "state": "none"}),
            ("an empty file", "", {111}, {}, unread("?", None)),
            ("a half-written file", '{"pid": 111, "beat": ', {111}, {}, unread("?", None)),
            ("a list", "[1, 2]", {111}, {}, unread("?", None)),
            ("a string beat", json.dumps({**RUNNER_FIELDS, "beat": "soon"}), {111}, {}, unread("?", None)),
            ("a file that cannot be read", DIR, {111}, {}, unread("?", None)),
            ("a nan beat", {"beat": float("nan")}, {111}, {}, unread("?", None)),
            ("an infinite beat", {"beat": float("inf")}, {111}, {}, unread("?", None)),
            ("nan and infinite numbers read as None and the rest is kept",
             {"budget": float("nan"), "used": float("inf"), "swap": float("-inf")}, {111}, {},
             {**LIVE, "budget": None, "used": None, "swap": None}),
            ("a hold that is not a bool reads as None", {"load_hold": "yes", "swap_hold": 1}, {111}, {},
             {**LIVE, "load_hold": None, "swap_hold": None}),
            ("a bool hold is kept", {"load_hold": True, "swap_hold": False}, {111}, {},
             {**LIVE, "load_hold": True, "swap_hold": False}),
        ]
        for i, (name, content, alive, env, want) in enumerate(rows):
            path = self.run / f"runner-{i}.json"
            if isinstance(content, dict):
                write_runner(path, **content)
            elif content is not None:
                put_file(path, content)
            with self.subTest(name), patch.dict(os.environ, env):
                got = self.c.read_runner(path, alive, NOW)
                assert_same(self, got if "pid" in want else {k: v for k, v in got.items() if k != "pid"}, want)

    def test_reading_the_runner_changes_no_byte_mtime_or_entry_under_run_and_creates_no_lock(self):
        write_runner(self.path)
        queue = self.run / "queue"
        queue.mkdir()
        (queue / ".runner.lock").write_text("")
        os.utime(self.path, (NOW - 900, NOW - 900))
        before = self.run_listing()
        self.c.read_runner(self.path, frozenset({111}), NOW)
        self.c.read_runner(self.path, None, NOW)
        self.assertEqual(self.run_listing(), before)

    def run_listing(self):
        """Every path under run/ with its kind, bytes and mtime."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}


class QueueCollectTests(unittest.TestCase):
    """collect() over a fixture run/ folder: the snapshot's builds["queue"], the job fields that never reach the
    snapshot, CODETEAM_QUEUE_DIR and CODETEAM_QUEUE_CONF, and the deck writing nothing under run/."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / "run"
        self.queue = self.run / "queue"
        self.queue.mkdir(parents=True)
        (self.run / "queue.toml").write_text(QUEUE_TOML)
        self.teams = self.root / "teams"
        self.projects = self.root / "projects"
        self.metrics = self.root / "metrics"
        for d in (self.teams, self.projects, self.metrics):
            d.mkdir()
        self.herdr = ReadOnlyHerdr(agents=[], panes=[])
        clear_queue_env(self)

    def snapshot(self, now=NOW, cache=None):
        return self.c.collect(teams_dir=self.teams, now=now, herdr=self.herdr, ps_text=PS_RUNNER,
                              queue_dir=self.queue, metrics_dir=self.metrics, projects_dir=self.projects, cache=cache,
                              state_dir=self.root / "empty-state")

    def record_run(self):
        """Every path under run/ with its kind, bytes and mtime: a write, a new file or a moved mtime shows here."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}

    def test_collect_gives_the_queue_the_contract_shape_and_no_job_env_or_command(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=111, cost=2.5, team="tessa",
                                      env={"ZONE_TOKEN": "env-marker-4417"},
                                      command="make zone-test-one DIR=cmd-marker-9021"))
        snap = self.snapshot()
        self.assertNotIn("slots", snap["builds"])
        queue = snap["builds"]["queue"]
        self.assertEqual(set(queue), {"state", "unknown", "runner", "classes"})
        self.assertEqual((queue["state"], queue["unknown"]), ("ok", 0))
        self.assertEqual(set(queue["runner"]), RUNNER_KEYS)
        self.assertEqual([c["class"] for c in queue["classes"]], ["full", "post", "pre", "dev"])
        for c in queue["classes"]:
            with self.subTest(cls=c["class"]):
                self.assertEqual(set(c), {"class", "guaranteed", "ceiling", "held", "running", "queued", "waits",
                                          "broken"})
                self.assertEqual(set(c["waits"]), {"n", "median_s", "max_s", "window_h"})
        running = queue_class(queue, "full")["running"]
        self.assertEqual(tickets(running), ["r1"])
        self.assertTrue({"running_s", "pid_alive", "ticket", "team", "cost"} <= set(running[0]), running[0])
        text = json.dumps(snap)
        self.assertNotIn("env-marker-4417", text)
        self.assertNotIn("cmd-marker-9021", text)

    def test_collect_finds_the_queue_and_its_config(self):
        """Each row: the environment (paths relative to the row's folder, which is also CT_HOME), whether
        collect is given queue_dir (run/queue) and queue_conf, the files written, and what builds["queue"] gives:
        the full class's running tickets or its ceiling."""
        rows = [
            ("CODETEAM_QUEUE_DIR when no queue_dir is given", {"CODETEAM_QUEUE_DIR": "run/queue"}, False, None,
             {"run/queue/env-job.json": job("env-job", state="running", started=NOW - 60, pid=111)},
             "running", ["env-job"]),
            ("an empty CODETEAM_QUEUE_DIR means unset and the run queue is read", {"CODETEAM_QUEUE_DIR": ""}, False,
             None, {"run/queue/run-job.json": job("run-job", state="running", started=NOW - 60, pid=111)},
             "running", ["run-job"]),
            ("an explicit queue_dir beats CODETEAM_QUEUE_DIR", {"CODETEAM_QUEUE_DIR": "other/queue"}, True, None,
             {"other/queue/other-job.json": job("other-job", state="running", started=NOW - 60, pid=111),
              "run/queue/mine.json": job("mine", state="running", started=NOW - 60, pid=111)},
             "running", ["mine"]),
            ("CODETEAM_QUEUE_CONF points the config elsewhere", {"CODETEAM_QUEUE_CONF": "elsewhere.toml"}, True, None,
             {"elsewhere.toml": "[classes.full]\nguaranteed = 1\nceiling = 5\n"}, "ceiling", 5),
            ("an explicit queue_conf beats CODETEAM_QUEUE_CONF", {"CODETEAM_QUEUE_CONF": "env.toml"}, True,
             "explicit.toml", {"explicit.toml": "[classes.full]\nceiling = 3\n",
                               "env.toml": "[classes.full]\nceiling = 5\n"}, "ceiling", 3),
            ("an empty CODETEAM_QUEUE_CONF means unset and the queue.toml beside the queue is read",
             {"CODETEAM_QUEUE_CONF": ""}, True, None,
             {"run/queue.toml": "[classes.full]\nguaranteed = 1\nceiling = 4\n"}, "ceiling", 4),
        ]
        for i, (name, env, given_dir, given_conf, files, field, want) in enumerate(rows):
            root = self.root / f"row-{i}"
            (root / "run" / "queue").mkdir(parents=True)
            (root / "run" / "queue.toml").write_text(QUEUE_TOML)
            for rel, content in files.items():
                put_file(root / rel, json.dumps(content) if isinstance(content, dict) else content)
            kwargs = {"queue_dir": root / "run" / "queue"} if given_dir else {}
            if given_conf:
                kwargs["queue_conf"] = root / given_conf
            with self.subTest(name), patch("codeteam2.deck.collect.CT_HOME", root), \
                    patch.dict(os.environ, {k: v and str(root / v) for k, v in env.items()}):
                snap = self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                                      metrics_dir=self.metrics, projects_dir=self.projects,
                                      state_dir=self.root / "empty-state", **kwargs)
                full = queue_class(snap["builds"]["queue"], "full")
                self.assertEqual(tickets(full["running"]) if field == "running" else full["ceiling"], want)

    def test_collect_runs_no_sysctl(self):
        calls = []

        def refuse(argv, *args, **kwargs):
            calls.append(argv)
            raise FileNotFoundError(2, "not run in a test", argv[0])

        with patch("codeteam2.deck.collect.subprocess.run", side_effect=refuse):
            self.snapshot()
        self.assertEqual([argv for argv in calls if "sysctl" in str(argv)], [])

    def test_the_deck_never_writes_under_run(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=4242, cost=1.0,
                                      env={"K": "v"}))
        put_job(self.queue, "q1", job("q1", submitted=NOW - 30))
        put_job(self.queue, "d1", job("d1", state="done", submitted=NOW - 900, started=NOW - 600,
                                      finished=NOW - 500))
        (self.queue / "half.json").write_text('{"ticket": "t2", "sta')
        (self.queue / ".runner.lock").write_text("")
        write_runner(self.run / "queue-runner.json")
        before = self.record_run()
        cache = self.c.Cache()
        first = self.snapshot(cache=cache)
        self.snapshot(now=NOW + 5, cache=cache)
        self.assertEqual(tickets(queue_class(first["builds"]["queue"], "full")["running"]), ["r1"])
        self.assertEqual(self.record_run(), before)

    def test_the_queue_view_and_the_runner_state_are_recomputed_every_5_seconds(self):
        runner = self.run / "queue-runner.json"
        write_runner(runner, used=1.0, budget=6)
        put_job(self.queue, "q1", job("q1", submitted=NOW - 60))
        cache = self.c.Cache()
        first = self.snapshot(now=NOW, cache=cache)["builds"]["queue"]
        self.assertEqual(tickets(queue_class(first, "full")["queued"]), ["q1"])
        put_job(self.queue, "q2", job("q2", submitted=NOW - 30))
        write_runner(runner, used=4.0, budget=8, beat=NOW + 2)
        held = self.snapshot(now=NOW + 2, cache=cache)["builds"]["queue"]
        self.assertEqual(tickets(queue_class(held, "full")["queued"]), ["q1"])
        self.assertEqual((held["runner"]["used"], held["runner"]["budget"]), (1.0, 6))
        due = self.snapshot(now=NOW + 5, cache=cache)["builds"]["queue"]
        self.assertEqual(tickets(queue_class(due, "full")["queued"]), ["q1", "q2"])
        self.assertEqual((due["runner"]["used"], due["runner"]["budget"]), (4.0, 8))


class IntegrationTests(CollectEndToEndCase):
    """collect() end to end over a fixture tree: tessa is a codeteam2 team, bramble is still on v1."""

    def test_the_snapshot(self):
        json.dumps(self.snap)
        tessa = self._team("tessa")
        orc, lane = self._session(tessa, "Orc-Tessa"), self._session(tessa, "Coord-a")
        kinds = {a["kind"] for a in self.snap["alerts"]}
        rows = [
            ("the codeteam2 team is up", tessa["state"], "up"),
            ("with its sessions", sorted(s["name"] for s in tessa["sessions"]), ["Coord-a", "Orc-Tessa"]),
            ("the orchestrator's turn ended", orc["transcript_state"], "ended"),
            ("the orchestrator is between turns", orc["flags"]["between_turns"], True),
            ("the orchestrator's context", orc["context"]["used_pct"], 42.0),
            ("the lane is blocked, for 300 s, and held",
             (lane["flags"]["blocked"], lane["flags"]["blocked_for_s"], lane["flags"]["held"]), (True, 300, True)),
            ("the alerts carry blocked and held", {"blocked", "held"} <= kinds, True),
            ("and no heartbeat alert", "heartbeat" in kinds, False),
            ("a team whose v2 folder does not exist is v1", self._team("bramble")["state"], "v1"),
            ("with no sessions", self._team("bramble")["sessions"], []),
            ("and gets no v2 folder created", (self.bramble_home / "v2").exists(), False),
        ]
        for name, got, want in rows:
            with self.subTest(name):
                assert_same(self, got, want)


def metrics_row(sid, ts, cost, cwd, pad=0):
    """A status-line record of session sid: its time, its cost so far, and its folder (raw.cwd)."""
    raw = {"session_id": sid, "cwd": str(cwd), "cost": {"total_cost_usd": cost}}
    if pad:
        raw["pad"] = "x" * pad
    return {"ts": iso(ts), "session_id": sid, "cwd": str(cwd), "raw": raw}


def du_output(root, sizes_gb):
    """`du -k -d 6` lines for {path under root, '' for the root itself: size in GB}."""
    lines = []
    for rel, gb in sizes_gb.items():
        path = f"{root}/{rel}" if rel else str(root)
        lines.append(f"{int(gb * 2 ** 20)}\t{path}")
    return "\n".join(lines) + "\n"


def disk_tree(root):
    """A team folder: wt-a holds a .git file, wt-a2 (a name that starts like wt-a) and wt-b to wt-f hold a .git
    folder, a worktree is nested inside wt-a, and a plain folder holds a .build. Returns the sizes (GB) a du of it
    would print."""
    root.mkdir()
    (root / "wt-a").mkdir()
    (root / "wt-a" / ".git").write_text("gitdir: /main/.git/worktrees/wt-a\n")
    (root / "wt-a" / "nested" / ".git").mkdir(parents=True)
    for name in ("wt-a2", "wt-b", "wt-c", "wt-d", "wt-e", "wt-f"):
        (root / name / ".git").mkdir(parents=True)
    (root / "plain" / ".build").mkdir(parents=True)
    return {"": 40.0, "wt-a": 6.0, "wt-a/cargo-target": 4.0, "wt-a/src": 1.0, "wt-a/nested": 3.5,
            "wt-a2": 5.5, "wt-b": 5.0, "wt-b/cargo-target": 0.75, "wt-b/target": 2.0, "wt-b/.build": 1.0,
            "wt-b/node_modules": 1.0, "wt-b/.codegraph": 0.5, "wt-b/scratchpad": 0.25,
            "wt-c": 4.0, "wt-d": 3.0, "wt-e": 2.0, "wt-f": 1.0, "plain": 9.0, "plain/.build": 9.0}


def silent_lane_snapshot(collect, root, wt, ps_text=""):
    herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                          panes=[{"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text=ps_text,
                           **silent_lane_fixture(root, wt))


def lane_agent(snap):
    return snap["teams"][0]["sessions"][0]["agents"][0]


class DiskScanTests(unittest.TestCase):
    """parse_du over a fixture tree, DiskScanner.scan_pass with du patched, and collect()'s disk entries."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _team(self, v2):
        """A team's folder (the scanned root) and its home, with the home's v2 folder only when v2 is set."""
        root = self.root / "team-x"
        home = root / "team"
        home.mkdir(parents=True)
        if v2:
            (home / "v2").mkdir()
        return root, home

    def _scanner(self, root, home):
        return self.c.DiskScanner({"tessa": root}, interval_s=600, cache_dir_for=lambda name: home / "v2" / "deck")

    def _du(self, text):
        return patch("codeteam2.deck.collect.subprocess.run",
                     return_value=subprocess.CompletedProcess(["du"], 0, stdout=text, stderr=""))

    def test_parse_du(self):
        root = self.root / "team"
        got = self.c.parse_du(du_output(root, disk_tree(root)), root)
        parts = {w["path"]: w["parts"] for w in got["worktrees"]}
        rows = [
            # A worktree is a folder with a .git file or folder, and the walk does not go inside one.
            ("the five largest worktrees, largest first", [w["path"] for w in got["worktrees"]],
             [f"{root}/wt-a", f"{root}/wt-a2", f"{root}/wt-b", f"{root}/wt-c", f"{root}/wt-d"]),
            ("their sizes", [w["size_gb"] for w in got["worktrees"]], [6.0, 5.5, 5.0, 4.0, 3.0]),
            ("the team's size", got["size_gb"], 40.0),
            ("part sizes are kept for the build and cache folders only", parts[f"{root}/wt-b"],
             {"cargo-target": 0.75, "target": 2.0, ".build": 1.0, "node_modules": 1.0, ".codegraph": 0.5,
              "scratchpad": 0.25}),
            ("a worktree's other folders are not parts", parts[f"{root}/wt-a"], {"cargo-target": 4.0}),
        ]
        for name, value, want in rows:
            with self.subTest(name):
                self.assertEqual(value, want)

    def test_a_scan_pass_writes_the_team_disk_json_when_its_v2_folder_exists(self):
        root, home = self._team(v2=True)
        with self._du(du_output(root, {"": 2.0, "wt-a": 1.0})) as du:
            self._scanner(root, home).scan_pass()
        disk = json.loads((home / "v2" / "deck" / "disk.json").read_text())
        self.assertEqual(disk["size_gb"], 2.0)
        self.assertEqual(du.call_args.args[0], ["nice", "-n", "19", "du", "-k", "-d", "6", str(root)])

    def test_a_scan_pass_creates_nothing_when_the_team_has_no_v2_folder(self):
        root, home = self._team(v2=False)
        with self._du(du_output(root, {"": 2.0})):
            self._scanner(root, home).scan_pass()
        self.assertEqual(os.listdir(home), [])

    def test_a_scan_pass_skips_a_fresh_disk_json_until_a_scan_is_forced(self):
        root, home = self._team(v2=True)
        deck = home / "v2" / "deck"
        deck.mkdir()
        (deck / "disk.json").write_text(json.dumps({"at": time.time() - 30, "size_gb": 1.0, "worktrees": []}))
        scanner = self._scanner(root, home)
        with self._du(du_output(root, {"": 3.0})) as du:
            scanner.scan_pass()
            skipped = du.call_count
            scanner._force = True
            scanner.scan_pass()
        self.assertEqual(skipped, 0)
        self.assertEqual(json.loads((deck / "disk.json").read_text())["size_gb"], 3.0)
        self.assertEqual(du.call_count, 1)

    def test_collect_gives_a_v1_team_its_scanner_entry_and_the_scanner_entry_beats_disk_json(self):
        root = self.root
        teams = root / "teams"
        teams.mkdir()
        write_manifest(teams / "tessa.toml", "tessa", root / "team-tessa", root / "repo-tessa")
        write_manifest(teams / "bramble.toml", "bramble", root / "team-bramble", root / "repo-bramble")
        tessa_home = root / "team-tessa" / "team"
        (tessa_home / "v2" / "launch").mkdir(parents=True)
        (tessa_home / "v2" / "deck").mkdir()
        (tessa_home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {}}))
        (tessa_home / "v2" / "deck" / "disk.json").write_text(
            json.dumps({"at": NOW - 100, "size_gb": 1.0, "worktrees": []}))
        bramble_home = root / "team-bramble" / "team"
        bramble_home.mkdir(parents=True)
        (bramble_home / "team.json").write_text(json.dumps({"product": "bramble", "lanes": {}}))
        scanned = {"at": NOW, "teams": {"tessa": {"at": NOW, "size_gb": 9.0, "worktrees": []},
                                        "bramble": {"at": NOW, "size_gb": 4.0, "worktrees": []}}}
        folders = dict(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="",
                       queue_dir=root / "run" / "queue",
                       metrics_dir=root / "metrics", projects_dir=root / "projects", state_dir=root / "empty-state")
        with_scan = {t["name"]: t for t in self.c.collect(**folders, disk=scanned)["teams"]}
        alone = {t["name"]: t for t in self.c.collect(**folders)["teams"]}
        self.assertEqual(with_scan["bramble"]["state"], "v1")
        self.assertEqual(with_scan["bramble"]["disk"]["size_gb"], 4.0)
        self.assertEqual(with_scan["tessa"]["disk"]["size_gb"], 9.0)
        self.assertEqual(alone["tessa"]["disk"]["size_gb"], 1.0)
        self.assertIsNone(alone["bramble"]["disk"])


class IncrementalReadTests(unittest.TestCase):
    """seat_cost_today follows a growing status-line log, over one Cache shared by every read of a test."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        self.cache = collect.Cache()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_seat_cost_today_counts_todays_sessions_inside_the_worktree_root_and_later_records(self):
        root = self.root / "wt-tessa"
        log = self.root / "wt-tessa.jsonl"
        write_jsonl(log, [
            metrics_row("s-in", NOW - 6 * HOUR, 1.0, root / "sub"),
            metrics_row("s-in", NOW - HOUR, 2.5, root / "sub"),
            metrics_row("s-yesterday", NOW - 17 * HOUR, 5.0, root),
            metrics_row("s-outside", NOW - 2 * HOUR, 7.0, root.parent / (root.name + "2")),
        ])
        self.assertEqual(self.c.seat_cost_today(log, NOW, self.cache, root=str(root)), 2.5)
        self.assertEqual(self.c.seat_cost_today(log, NOW, self.cache), 9.5)
        append_text(log, json.dumps(metrics_row("s-new", NOW - 30 * MIN, 0.5, root)) + "\n")
        self.assertEqual(self.c.seat_cost_today(log, NOW, self.cache, root=str(root)), 3.0)

    def test_seat_cost_today_is_a_lower_bound_when_the_log_was_first_read_from_mid_file(self):
        root = self.root / "wt-tessa"
        big = self.root / "big.jsonl"
        write_jsonl(big, [metrics_row("old", NOW - 17 * HOUR, 1.0, root, pad=150) for _ in range(400)]
                    + [metrics_row("s-in", NOW - HOUR, 4.0, root / "sub")])
        small = self.root / "small.jsonl"
        write_jsonl(small, [metrics_row("s-in", NOW - HOUR, 1.0, root / "sub")])
        self.assertEqual(self.c.seat_cost_today(big, NOW, self.cache, root=str(root)), 4.0)
        self.assertTrue(self.cache.follow[("metrics", str(big))]["partial"])
        self.assertEqual(self.c.seat_cost_today(small, NOW, self.cache, root=str(root)), 1.0)
        self.assertFalse(self.cache.follow[("metrics", str(small))]["partial"])


class NoGitTests(unittest.TestCase):
    """A manifest without repo_name, a repo whose .git/config names its origin, and a lane in a linked worktree.
    collect() names the lane's folder as v1 does, and runs no git."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_collect_names_the_lane_folder_from_the_origin_as_v1_does_and_runs_no_git(self):
        root = self.root
        repo = root / "repo-folder"
        (repo / ".git").mkdir(parents=True)
        (repo / ".git" / "config").write_text(
            '[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n'
            "\turl = git@github.com:codedaptive/moot-ee-bench.git\n"
            "\tfetch = +refs/heads/*:refs/remotes/origin/*\n")
        team_root = root / "team-tessa"
        teams = root / "teams"
        teams.mkdir()
        (teams / "tessa.toml").write_text(f'product = "tessa"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
                                          f'worktree_root = {json.dumps(str(team_root))}\n')
        home = team_root / "team"
        (home / "v2" / "launch").mkdir(parents=True)
        (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {"a": {"path": "."}}}))
        gitdir = repo / ".git" / "worktrees" / "moot-ee-bench-exchange-a"
        gitdir.mkdir(parents=True)
        (gitdir / "commondir").write_text("../..\n")
        lane = team_root / "workcrews" / "a" / "moot-ee-bench-exchange-a"
        lane.mkdir(parents=True)
        (lane / ".git").write_text(f"gitdir: {gitdir}\n")
        herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "idle"}],
                              panes=[{"pane_id": "p-a", "label": "tessa-a"}])
        calls = []

        def refuse(argv, *args, **kwargs):
            calls.append(list(argv) if isinstance(argv, (list, tuple)) else str(argv).split())
            raise OSError("the deck runs no git")

        with patch("subprocess.run", side_effect=refuse), patch("subprocess.Popen", side_effect=refuse), \
                patch("subprocess.check_output", side_effect=refuse):
            snap = self.c.collect(teams_dir=teams, now=NOW, herdr=herdr, ps_text="",
                                  queue_dir=root / "run" / "queue",
                                  metrics_dir=root / "metrics", projects_dir=root / "projects",
                                  state_dir=root / "empty-state")
        git_calls = [c for c in calls if c and os.path.basename(c[0]) == "git"]
        self.assertEqual(git_calls, [], calls)
        tessa = snap["teams"][0]
        self.assertNotIn("error", tessa, tessa)
        lane_row = next((s for s in tessa["sessions"] if s["name"] == "Coord-a"), None)
        self.assertIsNotNone(lane_row, tessa)
        # v1's lane_wt: <repo name>-<short target>-<lane>, the repo name from origin (repo_name_of), target exchange.
        repo_name, short_target = "moot-ee-bench", "exchange"
        self.assertEqual(lane_row["cwd"], str(team_root / "workcrews" / "a" / f"{repo_name}-{short_target}-a"))


class SilentAgentTests(unittest.TestCase):
    """A silent subagent is stalled unless a build tool runs in its worktree; when ps did not answer it is not
    stalled (no process list says it has no build), and the snapshot's errors name ps."""

    def setUp(self):
        from codeteam2.deck import collect, model
        self.c, self.m = collect, model
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_a_silent_agent_is_not_stalled_when_the_process_list_is_none(self):
        agent = {"id": "s1", "type": "coder", "description": "port", "depth": 1, "parent": None, "finished": False,
                 "worktree": "/t/wt-a", "started": NOW - HOUR, "last_write": NOW - 13 * MIN, "last_state": "in-turn",
                 "tokens": None}
        sess = {"team": "tessa", "key": "a", "name": "Coord-a", "role": "lane", "cwd": "/t/wt-s",
                "herdr": {"status": "working", "since": NOW - 600}, "transcript_state": "in-turn",
                "transcript_mtime": NOW - 60, "mail": None, "draft_since": None, "api_error": None,
                "agents": [agent]}
        team = {"name": "tessa", "state": "up", "heartbeat_age_s": 5, "cap": None, "lanes_running": 0,
                "disk": None, "sessions": [sess]}
        snap = {"version": 1, "at": NOW, "teams": [team], "volume": {"free_gb": 200.0},
                "builds": {"queue": {}, "warms": [], "largest": [], "procs": None},
                "disk_at": None, "alerts": []}
        self.m.derive(snap, NOW, dict(self.m.THRESHOLDS))
        self.assertFalse(agent["flags"]["stalled"])

    def test_collect_flags_a_silent_agent(self):
        wt = self.root / "wt-a"
        rows = [
            ("named only by a tail or less process it is stalled",
             f"  PID ELAPSED ARGS\n 3001 13:00 tail -f {wt}/log\n 3002 13:00 less {wt}/x\n", True),
            ("when ps fails it is not stalled and the errors name ps", None, False),
        ]
        for i, (name, ps_text, stalled) in enumerate(rows):
            root = self.root / f"row-{i}"
            ps_fails = patch("codeteam2.deck.collect.subprocess.run", side_effect=FileNotFoundError(2, "no ps", "ps"))
            with self.subTest(name), ps_fails if ps_text is None else contextlib.nullcontext():
                snap = silent_lane_snapshot(self.c, root, wt, ps_text)
                self.assertIs(lane_agent(snap)["flags"]["stalled"], stalled)
                if ps_text is None:
                    self.assertTrue(any(e.startswith("ps") for e in snap["errors"]), snap["errors"])


class CacheRefreshTests(unittest.TestCase):
    """Several collect() calls over one Cache, `now` moved forward (NOW, NOW+2, NOW+5, NOW+6). Each source is changed
    on disk and the next refresh within its cadence must show it: state.json and ps every refresh, messages and the
    session sources every 5 s. Lane a is working in herdr; its subagent s1 has been silent for 13 minutes in wt."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.teams, self.projects = root / "teams", root / "projects"
        self.metrics, self.queue = root / "metrics", root / "run" / "queue"
        for d in (self.teams, self.projects, self.metrics, self.queue):
            d.mkdir(parents=True)
        self.wt = root / "wt-a"
        write_manifest(self.teams / "tessa.toml", "tessa", root / "team-tessa", root / "repo-tessa")
        self.home = root / "team-tessa" / "team"
        (self.home / "v2" / "launch").mkdir(parents=True)
        self.team_json = self.home / "team.json"
        self.state = self.home / "v2" / "state.json"
        self.write_lanes(["a"], at=NOW - 600)
        self.state.write_text(json.dumps({"a": {"status": "working", "state_since": NOW - 600, "sid": "sid-a"}}))
        self.touch(self.state, NOW - 600)
        self.store = Store(self.home / "v2" / "messages.db")
        self.addCleanup(self.store.db.close)
        turns = self.projects / "-tessa"
        turns.mkdir()
        self.transcript = turns / "sid-a.jsonl"
        write_jsonl(self.transcript, [USER_TURN])
        self.subs = turns / "sid-a" / "subagents"
        self.subs.mkdir(parents=True)
        self.write_subagent("s1", finished=False, last_write=NOW - 13 * MIN)
        self.touch(self.subs, NOW - 13 * MIN)
        self.cache = collect.Cache()

    def touch(self, path, at):
        """A distinct mtime, so a test never depends on the clock's resolution."""
        os.utime(path, (at, at))

    def write_lanes(self, keys, at):
        self.team_json.write_text(json.dumps({"product": "tessa", "lanes": {k: {"path": "."} for k in keys}}))
        self.touch(self.team_json, at)

    def write_subagent(self, agent_id, finished, last_write):
        meta = self.subs / f"agent-{agent_id}.meta.json"
        meta.write_text(json.dumps({"agentType": "coder", "description": "port the parser", "spawnDepth": 1,
                                    "parentAgentId": None, "finished": finished,
                                    "inheritedWorktreePath": str(self.wt)}))
        self.touch(meta, last_write)
        jsonl = self.subs / f"agent-{agent_id}.jsonl"
        write_jsonl(jsonl, [USER_TURN])
        self.touch(jsonl, last_write)

    def refresh(self, at, ps_text="", lanes=("a",)):
        """One collect() over the shared cache at time `at`; herdr shows each of `lanes` working."""
        herdr = ReadOnlyHerdr(
            agents=[{"pane_id": f"p-{k}", "name": f"tessa-{k}", "agent_status": "working"} for k in lanes],
            panes=[{"pane_id": f"p-{k}", "label": f"tessa-{k}"} for k in lanes])
        return self.c.collect(teams_dir=self.teams, now=at, herdr=herdr, ps_text=ps_text, queue_dir=self.queue,
                              metrics_dir=self.metrics,
                              projects_dir=self.projects, cache=self.cache, state_dir=self.teams.parent / "empty-state")

    def row(self, snap, key="a"):
        return next(s for s in snap["teams"][0]["sessions"] if s["key"] == key)

    def subagent(self, snap, agent_id="s1"):
        return next(a for a in self.row(snap)["agents"] if a["id"] == agent_id)

    def test_unchanged_transcript_cwd_reads_each_metrics_candidate_once(self):
        launch = Path(self.row(self.refresh(NOW))["cwd"])
        write_jsonl(self.transcript, [{**USER_TURN, "cwd": str(launch)}])
        self.touch(self.transcript, NOW + 1)
        write_jsonl(self.metrics / f"{launch.name}.jsonl", [metrics_row("sid-a", NOW, 1.25, launch)])
        with patch.object(self.c, "read_metrics", wraps=self.c.read_metrics) as read_metrics:
            row = self.row(self.refresh(NOW + 5))
        self.assertEqual(row["cost"]["session_usd"], 1.25)
        self.assertEqual(read_metrics.call_count, 1)

    def test_tail_window_matches_fresh_cache_with_short_underlying_reads(self):
        real_open, real_pread = builtins.open, os.pread
        reads = []
        transcript = self.transcript

        class ShortRaw(io.RawIOBase):
            def __init__(self, raw):
                self.raw = raw

            def readable(self):
                return True

            def seekable(self):
                return True

            def seek(self, offset, whence=0):
                return self.raw.seek(offset, whence)

            def tell(self):
                return self.raw.tell()

            def readinto(self, buf):
                reads.append("buffered")
                return self.raw.readinto(memoryview(buf)[:7])

            def close(self):
                self.raw.close()
                super().close()

        def short_open(file, mode="r", *args, **kwargs):
            if str(file) == str(transcript) and mode == "rb":
                return io.BufferedReader(ShortRaw(real_open(file, mode, buffering=0)))
            return real_open(file, mode, *args, **kwargs)

        def short_pread(fd, size, offset):
            reads.append("pread")
            return real_pread(fd, min(size, 7), offset)

        tool = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/first"}}]}}
        write_jsonl(transcript, [USER_TURN, tool])
        self.touch(transcript, NOW - 1)
        for step in range(3):
            if step == 1:
                append_text(transcript, json.dumps({"type": "system", "subtype": "turn_duration"}) + "\n")
                self.touch(transcript, NOW + 1)
            elif step == 2:
                write_jsonl(transcript, [{**USER_TURN, "message": {"content": "rebuilt"}}])
                self.touch(transcript, NOW + 2)
            reads.clear()
            with patch("builtins.open", side_effect=short_open), patch.object(os, "pread", side_effect=short_pread):
                warm = self.row(self.refresh(NOW + 5 * step))
            self.assertTrue(reads, "the transcript window did not use a capped read")
            cache, self.cache = self.cache, self.c.Cache()
            try:
                fresh = self.row(self.refresh(NOW + 5 * step))
            finally:
                self.cache = cache
            with self.subTest(step=step):
                self.assertEqual(warm, fresh)

    def test_appended_turn_is_collected_without_whole_tail_rereads(self):
        agent_path = self.subs / "agent-s1.jsonl"
        ended = {"type": "system", "subtype": "turn_duration"}
        write_jsonl(self.transcript, [USER_TURN, ended])
        write_jsonl(agent_path, [{"type": "assistant", "message": {"content": [], "usage": {"input_tokens": 1}}}])
        self.touch(self.transcript, NOW - 1)
        self.touch(agent_path, NOW - 1)
        before = self.row(self.refresh(NOW))
        self.assertEqual(before["transcript_state"], "ended")
        self.assertEqual(before["agents"][0]["last_state"], "ended")
        turn = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/new"}}],
            "usage": {"input_tokens": 7, "output_tokens": 3}}}
        for path in (self.transcript, agent_path):
            append_text(path, json.dumps(turn) + "\n")
            self.touch(path, NOW + 1)
        with patch.object(self.c, "tail_records", side_effect=AssertionError("whole tail reread")), \
             patch("codeteam2.scheduler._tail_lines", side_effect=AssertionError("state reread")):
            snap = self.refresh(NOW + 5)
        row = next((s for s in snap["teams"][0]["sessions"] if s["key"] == "a"), {})
        self.assertEqual(row.get("transcript_state"), "in-turn", snap["teams"][0])
        self.assertEqual(row["recent"]["tools"], [{"name": "Read", "summary": "/new"}])
        self.assertEqual((row["agents"][0]["last_state"], row["agents"][0]["tokens"]), ("in-turn", 10))

    def test_incremental_tails_match_fresh_cache_and_oracles(self):
        from codeteam2.scheduler import transcript_state

        agent_path = self.subs / "agent-s1.jsonl"
        tool = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/one"}}],
            "usage": {"input_tokens": 12, "cache_read_input_tokens": 3, "output_tokens": 2}}}
        initial = json.dumps({"type": "user", "message": {"content": "x" * (self.c.TAIL + 50)}}) + "\n"
        for path in (self.transcript, agent_path):
            path.write_text(initial + json.dumps(tool) + "\n")
            self.touch(path, NOW - 1)

        def values(snap):
            row = self.row(snap)
            return (row["transcript_state"], row["recent"]["tools"],
                    [(a["last_state"], a["tokens"]) for a in row["agents"]])

        def check(at):
            warm = values(self.refresh(at))
            cache, self.cache = self.cache, self.c.Cache()
            try:
                fresh = values(self.refresh(at))
            finally:
                self.cache = cache
            records = self.c.tail_records(agent_path)
            turns = [r for r in records if r.get("type") in ("user", "assistant")]
            last = turns[-1] if turns else {}
            content = (last.get("message") or {}).get("content") or []
            state = "?" if not turns else "ended" if last["type"] == "assistant" and not any(
                isinstance(b, dict) and b.get("type") == "tool_use" for b in content) else "in-turn"
            usage = next(((r.get("message") or {}).get("usage") for r in reversed(turns)
                          if r["type"] == "assistant" and (r.get("message") or {}).get("usage")), None)
            tokens = None if usage is None else sum(usage.get(k) or 0 for k in
                ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
            oracle = (transcript_state(self.transcript, tail=self.c.TAIL)[0],
                      self.c.recent_tools(self.c.tail_records(self.transcript)), [(state, tokens)])
            self.assertEqual(warm, fresh)
            self.assertEqual(warm, oracle)

        check(NOW)
        user = {"type": "user", "cwd": str(self.wt), "message": {"content": "café"}}
        partial = json.dumps({"type": "system", "subtype": "turn_duration"})
        appends = [json.dumps(tool) + "\n", json.dumps(user, ensure_ascii=False) + "\n",
                   json.dumps({"type": "system", "subtype": "turn_duration"}) + "\n",
                   json.dumps(BOUNDARY) + "\n", json.dumps({"type": "user", "message": {"content": "a b"}},
                   ensure_ascii=False) + "\n", "not json\n", partial, "\n",
                   json.dumps({"type": "user", "message": {"content": "z" * (self.c.TAIL + 1)}}) + "\n"]
        for i, text in enumerate(appends, 1):
            for path in (self.transcript, agent_path):
                append_text(path, text)
                self.touch(path, NOW + i)
            with self.subTest(append=i):
                check(NOW + 5 * i)

        at = NOW + 5 * len(appends)
        for text in (json.dumps(USER_TURN) + "\n", json.dumps(tool) + "\n" + "x" * 100 + "\n"):
            at += 5
            for path in (self.transcript, agent_path):
                path.write_text(text)
                self.touch(path, at)
            with self.subTest(rewrite=at):
                check(at)

        # A same-size, same-mtime rename must still be noticed via inode. An in-place rewrite
        # preserving both size and the bytes before the offset is deliberately not detectable.
        for path in (self.transcript, agent_path):
            st = path.stat()
            replacement = path.with_suffix(".replacement")
            content = path.read_text().replace('"Read"', '"Edit"')
            self.assertEqual(len(content.encode()), st.st_size)
            replacement.write_text(content)
            os.utime(replacement, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(replacement, path)
        with self.subTest(replacement=True):
            check(at + 5)

    def test_json_snapshot_golden_and_warm_cache_after_appends(self):
        clear_queue_env(self)
        # The host's free disk would raise disk_low (under model.THRESHOLDS["disk_red_gb"]) into the alerts; a fixed
        # 100 GB keeps the snapshot independent of the machine. test_disk_low_alert_is_raised_under_50_gb_free
        # covers the alert itself.
        free_gb = patch.object(self.c, "_free_gb", return_value=100.0)
        free_gb.start()
        self.addCleanup(free_gb.stop)
        agent_path = self.subs / "agent-s1.jsonl"
        mid = self.store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        self.store.db.execute("UPDATE messages SET ts=? WHERE id=?", (iso(NOW - 60), mid))
        write_jsonl(self.transcript, [{**USER_TURN, "cwd": str(self.wt)}])
        write_jsonl(self.metrics / "wt-a.jsonl", [metrics_row("sid-a", NOW - 30, 1.25, self.wt)])
        self.touch(self.transcript, NOW - 10)
        self.touch(agent_path, NOW - 20)
        snap = self.refresh(NOW, ps_text="  PID ELAPSED ARGS\n")
        # Only volatile values are normalised: temp root is random, took_s is elapsed wall time,
        # free_gb is host disk space, and started is the filesystem's creation time.
        def normalised(snapshot):
            snapshot = copy.deepcopy(snapshot)
            snapshot["took_s"] = 0
            snapshot["volume"]["free_gb"] = None
            for team in snapshot["teams"]:
                team["free_gb"] = None
                for session in team["sessions"]:
                    for agent in session["agents"]:
                        agent["started"] = None
            return json.dumps(snapshot, sort_keys=True).replace(str(self.teams.parent), "<root>")

        golden = Path(__file__).with_name("deck_snapshot_golden.json")
        # Regenerate deliberately with DECK_REGENERATE_GOLDEN=1 on the recorded test command.
        if os.environ.get("DECK_REGENERATE_GOLDEN") == "1":
            golden.write_text(json.dumps(json.loads(normalised(snap)), sort_keys=True, indent=2) + "\n")
        self.assertEqual(normalised(snap), json.dumps(json.loads(golden.read_text()), sort_keys=True))
        self.assertIsNotNone(self.row(snap)["cost"])
        self.assertEqual(len(self.row(snap)["agents"]), 1)
        self.assertEqual(self.row(snap)["mail"]["waiting"], 1)
        turn = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/new"}}],
            "usage": {"input_tokens": 4}}}
        for path in (self.transcript, agent_path):
            append_text(path, json.dumps(turn) + "\n")
            self.touch(path, NOW + 1)
        warm = self.refresh(NOW + 5, ps_text="  PID ELAPSED ARGS\n")
        self.cache = self.c.Cache()
        fresh = self.refresh(NOW + 5, ps_text="  PID ELAPSED ARGS\n")
        warm["took_s"] = fresh["took_s"] = 0
        self.assertEqual(warm, fresh)

    def test_an_unchanged_refresh_two_seconds_later_gives_the_same_values(self):
        first = self.row(self.refresh(NOW))
        second = self.row(self.refresh(NOW + 2))
        for row in (first, second):
            self.assertEqual(row["transcript_state"], "in-turn")
            self.assertEqual([a["last_state"] for a in row["agents"]], ["in-turn"])
        self.assertEqual(self.summary(first), self.summary(second))

    def summary(self, row):
        """The fields that do not move with the clock: a cache hit must keep them."""
        return {"transcript_state": row["transcript_state"], "transcript_mtime": row["transcript_mtime"],
                "herdr": row["herdr"], "mail": row["mail"], "recent": row["recent"],
                "agents": [(a["id"], a["finished"], a["last_state"], a["last_write"], a["tokens"])
                           for a in row["agents"]]}

    def test_a_subagent_rewritten_as_finished_shows_as_finished_by_plus_5(self):
        self.assertFalse(self.subagent(self.refresh(NOW))["finished"])
        meta = self.subs / "agent-s1.meta.json"
        data = json.loads(meta.read_text())
        data["finished"] = True
        meta.write_text(json.dumps(data))
        self.touch(meta, NOW + 2)
        self.refresh(NOW + 2)
        agent = self.subagent(self.refresh(NOW + 5))
        self.assertTrue(agent["finished"])
        self.assertFalse(agent["flags"]["stalled"])

    def test_a_subagent_added_to_the_folder_with_its_jsonl_shows_by_plus_5(self):
        self.assertEqual([a["id"] for a in self.row(self.refresh(NOW))["agents"]], ["s1"])
        self.write_subagent("s2", finished=False, last_write=NOW + 2)
        self.touch(self.subs, NOW + 2)
        self.refresh(NOW + 2)
        self.assertEqual([a["id"] for a in self.row(self.refresh(NOW + 5))["agents"]], ["s1", "s2"])

    def test_a_state_json_change_shows_on_the_next_refresh(self):
        before = self.row(self.refresh(NOW))
        self.assertEqual(before["herdr"]["since"], NOW - 600)
        self.assertFalse(before["flags"]["typing"])
        self.state.write_text(json.dumps(
            {"a": {"status": "working", "state_since": NOW + 1, "sid": "sid-a", "draft_since": NOW + 1}}))
        self.touch(self.state, NOW + 2)
        after = self.row(self.refresh(NOW + 2))
        self.assertEqual(after["herdr"]["since"], NOW + 1)
        self.assertEqual(after["draft_since"], NOW + 1)
        self.assertTrue(after["flags"]["typing"])

    def test_a_message_marked_held_shows_in_the_session_mail_by_the_next_5_second_refresh(self):
        mid = self.store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        self.store.db.execute("UPDATE messages SET ts=? WHERE id=?", (iso(NOW - 10 * MIN), mid))
        self.assertEqual(self.row(self.refresh(NOW))["mail"]["held"], 0)
        self.assertTrue(self.store.mark(mid, "held", "agent_blocked"))
        self.refresh(NOW + 2)
        row = self.row(self.refresh(NOW + 5))
        self.assertEqual(row["mail"]["held"], 1)
        self.assertTrue(row["flags"]["held"])

    def test_a_build_in_the_agent_worktree_clears_stalled_and_a_different_ps_text_brings_it_back(self):
        self.assertTrue(self.subagent(self.refresh(NOW))["flags"]["stalled"])
        build = f"  PID ELAPSED ARGS\n 3002 02:00 cargo build --manifest-path {self.wt}/Cargo.toml\n"
        self.assertFalse(self.subagent(self.refresh(NOW + 2, ps_text=build))["flags"]["stalled"])
        self.assertTrue(self.subagent(self.refresh(NOW + 6, ps_text="  PID ELAPSED ARGS\n"))["flags"]["stalled"])

    def test_a_lane_added_to_team_json_gets_a_row_on_the_next_refresh(self):
        before = self.refresh(NOW, lanes=("a", "b"))
        self.assertNotIn("b", [s["key"] for s in before["teams"][0]["sessions"]])
        self.write_lanes(["a", "b"], at=NOW + 2)
        row = self.row(self.refresh(NOW + 2, lanes=("a", "b")), key="b")
        self.assertEqual(row["herdr"]["status"], "working")
        self.assertEqual(row["role"], "lane")

    def test_an_end_of_turn_record_appended_while_herdr_says_working_shows_between_turns_by_plus_5(self):
        self.assertFalse(self.row(self.refresh(NOW))["flags"]["between_turns"])
        append_text(self.transcript, json.dumps({"type": "system", "subtype": "turn_duration"}) + "\n")
        self.touch(self.transcript, NOW + 2)
        self.refresh(NOW + 2)
        row = self.row(self.refresh(NOW + 5))
        self.assertEqual(row["transcript_state"], "ended")
        self.assertTrue(row["flags"]["between_turns"])

    def test_a_refresh_an_hour_on_prunes_unused_entries_and_keeps_the_live_session_and_its_output(self):
        first = self.row(self.refresh(NOW))
        ghost_run, ghost_meta = ("session", "tessa", "ghost", "sid-ghost"), str(self.subs / "agent-ghost.meta.json")
        self.cache.runs[ghost_run] = (NOW, None)
        self.cache.metas[ghost_meta] = ((1, 1), {"finished": True})
        second = self.row(self.refresh(NOW + self.c.RECENT_END_S + 60))
        # dict.keys(), not `in`: a _Kept membership test would stamp the key as used again.
        self.assertNotIn(ghost_run, dict.keys(self.cache.runs))
        self.assertNotIn(ghost_meta, dict.keys(self.cache.metas))
        self.assertIn(("session", "tessa", "a", "sid-a"), dict.keys(self.cache.runs))
        self.assertIn(str(self.subs / "agent-s1.meta.json"), dict.keys(self.cache.metas))
        self.assertEqual(second["transcript_state"], "in-turn")
        self.assertEqual(self.summary(second), self.summary(first))


def status_row(sid, ts, used, cost, cwd):
    """A status-line record of session sid with its context use and its cost so far, written from folder cwd."""
    raw = {"session_id": sid, "cwd": str(cwd), "context_window": {"used_percentage": used,
                                                                  "context_window_size": 1000000},
           "cost": {"total_cost_usd": cost}, "model": {"id": "claude-opus"}}
    return {"ts": iso(ts), "session_id": sid, "cwd": str(cwd), "raw": raw}


def orc_team(root, repo_name="repo-tessa"):
    """Team tessa with the orchestrator (sid-orc, launched in root/<repo_name>) and lane a (sid-a), both working in
    herdr. Returns (the folders collect() reads, the team's v2 folder, the orchestrator's launch folder)."""
    folders = {name: root / name for name in ("teams", "projects", "metrics")}
    queue = root / "run" / "queue"
    for folder in (*folders.values(), queue):
        folder.mkdir(parents=True)
    repo = root / repo_name
    write_manifest(folders["teams"] / "tessa.toml", "tessa", root / "team-tessa", repo)
    home = root / "team-tessa" / "team"
    (home / "v2" / "launch").mkdir(parents=True)
    (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {"a": {"path": "."}}}))
    (home / "v2" / "state.json").write_text(json.dumps({
        "orc": {"status": "working", "state_since": NOW - 600, "sid": "sid-orc"},
        "a": {"status": "working", "state_since": NOW - 600, "sid": "sid-a"}}))
    (folders["projects"] / "-tessa").mkdir()
    return ({"teams_dir": folders["teams"], "projects_dir": folders["projects"], "metrics_dir": folders["metrics"],
             "queue_dir": queue, "state_dir": root / "empty-state"}, home / "v2", repo)


def orc_team_snapshot(collect, dirs):
    herdr = ReadOnlyHerdr(
        agents=[{"pane_id": "p-orc", "name": "tessa-orc", "agent_status": "working"},
                {"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
        panes=[{"pane_id": "p-orc", "label": "tessa-orc"}, {"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text="", **dirs)


class SessionMetricsCwdTests(unittest.TestCase):
    """A session's status-line record is also looked for in the log named for the folder its transcript's last
    record names (DECISIONS 197): the orchestrator is launched in alpha-launch and has since moved to elsewhere."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_the_orchestrators_context_cost_and_seat_cost(self):
        """Each row: the logs (name: records of (sid, seconds before NOW or None for no ts, used %, cost, folder)),
        the transcript's last cwd (None: no cwd), whether elsewhere is a worktree holding sub, and the row's
        (used %, session cost) and seat cost (None: not checked). L is the launch folder, E elsewhere."""
        rows = [
            ("a record only in the log of the transcript's cwd",
             {"alpha-launch": [("sid-other", 60, 77, 7.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
            ("a newer record in the transcript's cwd log wins over an older one in the launch log",
             {"alpha-launch": [("sid-orc", 600, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
            ("a transcript without a cwd takes the launch log's record",
             {"alpha-launch": [("sid-orc", 600, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             None, False, (30, 5.0), None),
            # No .git anywhere: the cwd is its own root. 19.31 + 2.0 are under elsewhere; 100.0 is under the launch
            # folder and would be the sum if the launch root were used.
            ("a win in the transcript's cwd log counts seat cost under that cwd",
             {"elsewhere": [("sid-orc", 60, 19, 19.31, "E"), ("sid-x", 120, 5, 2.0, "E/sub"),
                            ("sid-y", 120, 5, 100.0, "L")]},
             "E", False, (19, 19.31), 21.31),
            # The cwd is elsewhere/sub inside the worktree elsewhere: the record is in sub.jsonl and seat cost covers
            # elsewhere (19.31 + 2.0), not only elsewhere/sub (19.31), nor the launch folder's 100.0.
            ("a win in the log of a cwd inside a worktree counts seat cost under the worktree's root",
             {"sub": [("sid-orc", 60, 19, 19.31, "E/sub"), ("sid-x", 120, 5, 2.0, "E/other"),
                      ("sid-y", 120, 5, 100.0, "L")]},
             "E/sub", True, (19, 19.31), 21.31),
            # The launch log's record is newer, so it wins; 30.0 + 4.0 are under the launch folder, and 50.0 (under
            # elsewhere) would be counted if the transcript cwd's root were used.
            ("a win in the launch log counts seat cost under the launch folder",
             {"alpha-launch": [("sid-orc", 60, 30, 30.0, "L"), ("sid-p", 120, 5, 4.0, "L/sub"),
                               ("sid-q", 120, 5, 50.0, "E")],
              "elsewhere": [("sid-orc", 600, 19, 19.31, "E")]},
             "E", False, (30, 30.0), 34.0),
            ("a timestamp tie takes the launch log's record",
             {"alpha-launch": [("sid-orc", 60, 30, 5.0, "L")], "elsewhere": [("sid-orc", 60, 19, 19.31, "E")]},
             "E", False, (30, 5.0), None),
            ("an undated record in the launch log loses to a dated one in the transcript's cwd log",
             {"alpha-launch": [("sid-orc", None, 30, 5.0, "L")], "elsewhere": [("sid-orc", 600, 19, 19.31, "E")]},
             "E", False, (19, 19.31), None),
        ]
        for i, (name, logs, last_cwd, worktree, cells, seat) in enumerate(rows):
            root = self.root / f"row-{i}"
            root.mkdir()
            dirs, _, launch = orc_team(root, "alpha-launch")
            elsewhere = root / "elsewhere"

            def folder(spec):
                head, _, rest = spec.partition("/")
                base = launch if head == "L" else elsewhere
                return base / rest if rest else base

            if worktree:
                (elsewhere / "sub").mkdir(parents=True)
                (elsewhere / ".git").mkdir()
            for log, records in logs.items():
                rows_out = []
                for sid, age, used, cost, where in records:
                    record = status_row(sid, NOW - (age or 0), used, cost, folder(where))
                    if age is None:
                        del record["ts"]
                    rows_out.append(record)
                write_jsonl(dirs["metrics_dir"] / f"{log}.jsonl", rows_out)
            last = {"type": "assistant", "timestamp": iso(NOW - 100),
                    "message": {"content": [{"type": "text", "text": "ok"}]}}
            first = {"type": "user", "timestamp": iso(NOW - 200), "message": {"content": "[codeteam] hi"}}
            if last_cwd is not None:
                last["cwd"], first["cwd"] = str(folder(last_cwd)), str(launch)
            write_jsonl(dirs["projects_dir"] / "-tessa" / "sid-orc.jsonl", [first, last])
            with self.subTest(name):
                team = orc_team_snapshot(self.c, dirs)["teams"][0]
                orc = next(s for s in team["sessions"] if s["key"] == "orc")
                cost = orc.get("cost") or {}
                self.assertEqual(((orc.get("context") or {}).get("used_pct"), cost.get("session_usd")), cells)
                if seat is not None:
                    self.assertAlmostEqual(cost.get("seat_today_usd"), seat)


class BroadcastCollectTests(unittest.TestCase):
    """Waiting broadcasts (a RULING, or a message to `all` in any case) counted apart from mail (DECISIONS 198), in
    the moot shape made small: a RULING to all fanned out to a, b and c (a's copy held), a NOTE to ALL for b, and
    for the orchestrator a RULING 90 minutes old and two REQUESTs 30 and 20 minutes old. Every existing count
    still covers every waiting message."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dirs, v2, _ = orc_team(Path(tmp.name))
        self.db = v2 / "messages.db"
        store = Store(self.db)

        def put(ts, kind, recipient, target, state="queued"):
            mid = store.add("general", "Orc-Tessa", kind, recipient, target, "a note")
            store.db.execute("UPDATE messages SET ts=?, state=?, delivered_at=? WHERE id=?",
                             (iso(ts), state, iso(ts) if state == "delivered" else None, mid))

        put(NOW - 4 * HOUR, "RULING", "all", "c", state="delivered")
        for target, state in (("a", "held"), ("b", "queued"), ("c", "queued")):
            put(NOW - 3 * HOUR, "RULING", "all", target, state=state)
        put(NOW - 2 * HOUR, "NOTE", "ALL", "b")
        put(NOW - 90 * MIN, "RULING", "Orc-Tessa", "orc")
        put(NOW - 30 * MIN, "REQUEST", "Orc-Tessa", "orc")
        put(NOW - 20 * MIN, "REQUEST", "Orc-Tessa", "orc")
        store.db.close()

    def test_read_messages_counts_the_waiting_broadcasts_and_each_targets_oldest_mail(self):
        m = self.c.read_messages(self.db, NOW)
        self.assertEqual((m["queued"], m["held"]), (6, 1))
        orc = m["by_target"]["orc"]
        self.assertEqual(orc["waiting"], 3)
        self.assertEqual(epoch(orc["oldest_waiting_ts"]), NOW - 90 * MIN)
        self.assertEqual(m.get("broadcasts_waiting"), 5)
        self.assertEqual(orc.get("broadcasts"), 1)
        self.assertEqual(m["by_target"]["b"].get("broadcasts"), 2)
        self.assertEqual(epoch(orc.get("oldest_mail_ts") or iso(0)), NOW - 30 * MIN)
        self.assertIsNone(m["by_target"]["a"].get("oldest_mail_ts"))

    def test_the_team_row_and_the_session_mail_cells_count_the_broadcasts_apart(self):
        """mail_waiting stays the total; a session's mail cell gives its broadcasts and its oldest mail's age."""
        team = orc_team_snapshot(self.c, self.dirs)["teams"][0]
        sessions = {s["key"]: s["mail"] for s in team["sessions"]}
        orc, lane = sessions["orc"], sessions["a"]
        rows = [
            ("the team's mail waiting is the total", team["mail_waiting"], 7),
            ("the team's held", team["messages"]["held"], 1),
            ("the team's broadcasts waiting", team.get("broadcasts_waiting"), 5),
            ("orc: waiting, held, oldest waiting", (orc["waiting"], orc["held"], orc["oldest_waiting_s"]),
             (3, 0, 90 * MIN)),
            ("orc: broadcasts and oldest mail", (orc.get("broadcasts"), orc.get("oldest_mail_s")), (1, 30 * MIN)),
            ("lane: waiting, held", (lane["waiting"], lane["held"]), (1, 1)),
            ("lane: broadcasts and no mail", (lane.get("broadcasts"), lane.get("oldest_mail_s")), (1, None)),
        ]
        for name, got, want in rows:
            with self.subTest(name):
                self.assertEqual(got, want)


class TeamManifestsTest(unittest.TestCase):
    """The deck shows a team whose manifest lives in its own repo (codeteam-jj, D380), beside production's teams/."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home, self.devlop = self.root / "codeteam", self.root / "devlop"
        for rel in ("codeteam/teams/moot.toml", "codeteam/teams/codeteam.toml",
                    "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
                    "devlop/team-codeteam-jj/design/codeteam-jj/teams/moot.toml",
                    "devlop/team-codeteam/design/codeteam-maint/teams/codeteam.toml",
                    "devlop/team-moot/design/mootx01/README.md", "devlop/team-bench/team/notes.txt"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("")

    def test_team_manifests(self):
        rows = [
            ("a team keeping its own manifest is shown and production wins a name", None,
             ["codeteam/teams/codeteam.toml", "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
              "codeteam/teams/moot.toml"]),
            ("a fixture folder is all a test sees", self.home / "teams",
             ["codeteam/teams/codeteam.toml", "codeteam/teams/moot.toml"]),
        ]
        for name, teams_dir, want in rows:
            with self.subTest(name):
                got = self.c.team_manifests(teams_dir, home=self.home, devlop=self.devlop)
                self.assertEqual([str(p.relative_to(self.root)) for p in got], want)


if __name__ == "__main__":
    unittest.main()
