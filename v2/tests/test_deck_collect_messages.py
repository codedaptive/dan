"""Tests for collect/_messages.py: the incremental messages.db summary, checked against read_messages."""
import datetime as dt
import gc
import os
import random
import sys
import tracemalloc
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import HOUR, MIN, NOW, CollectReaderCase, iso  # noqa: E402
from codeteam2.deck.collect._epoch import _epoch  # noqa: E402
from codeteam2.deck.collect._messages import _messages  # noqa: E402
from codeteam2.deck.collect.read_messages import read_messages  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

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
        result = _messages(ctx, path)
        self.assertEqual(result, read_messages(path, ctx.now))
        self.assertEqual((result["held"], result["queued"], sum(result["hourly"])), (1, 1, 0))
        store.db.execute("UPDATE messages SET state='dropped' WHERE id=?", (old,))
        ctx.now += MIN
        result = _messages(ctx, path)
        self.assertEqual(result, read_messages(path, ctx.now))
        self.assertNotIn("old", result["by_target"])

        returning = store.add("general", "sender", "REQUEST", "person", "returning", "clock rewind")
        store.db.execute("UPDATE messages SET ts=?, delivered_at=?, state='delivered' WHERE id=?",
                         (iso(midnight - 25 * HOUR), iso(midnight - 25 * HOUR), returning))
        self.assertEqual(_messages(ctx, path), read_messages(path, ctx.now))
        ctx.now = midnight - 2 * HOUR
        result = _messages(ctx, path)
        self.assertEqual(result, read_messages(path, ctx.now))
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
            self.assertEqual(_messages(ctx, path), read_messages(path, ctx.now), f"step {step}")

        store.db.close()
        for step, count in (("replaced", 8), ("rows vanished", 1)):
            replacement = self.root / f"{count}.db"
            other = Store(replacement)
            for i in range(count):
                other.add("general", "replacement", "REQUEST", "all", "a", f"replacement {i}")
            other.db.close()
            os.replace(replacement, path)
            ctx.now += MIN
            self.assertEqual(_messages(ctx, path), read_messages(path, ctx.now), step)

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
                expected = read_messages(path, NOW)
                gc.collect()
                baseline = tracemalloc.get_traced_memory()[0]
            finally:
                tracemalloc.stop()
            gc.collect()
            tracemalloc.start()
            try:
                result = _messages(ctx, path)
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
        _messages(ctx, path)
        store.add("general", "sender", "REQUEST", "recipient", "target", "new message")
        ctx.now += MIN
        with patch("codeteam2.deck.collect._mail_summary._epoch", wraps=_epoch) as parse, \
                patch("codeteam2.deck.collect._summarise_messages._epoch", parse):
            result = _messages(ctx, path)
        self.assertLessEqual(parse.call_count, 20)
        self.assertEqual(result, read_messages(path, ctx.now))

    def test_incremental_messages_reuse_same_object_without_opening_unchanged_db(self):
        path, _, _ = self._mail()
        ctx = SimpleNamespace(now=NOW, cache=self.c.Cache())
        first = _messages(ctx, path)
        ctx.now += 1
        with patch("codeteam2.deck.collect._messages.sqlite3.connect", side_effect=AssertionError("database opened")):
            second = _messages(ctx, path)
        self.assertIs(second, first)


if __name__ == "__main__":
    unittest.main()
