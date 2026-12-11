"""Tests for collect/_messages.py, the incremental messages.db summary. The expected summary comes from recount,
defined in this file: a plain SQL recount of the same rows, with no cache and nothing imported from collect/."""
import datetime as dt
import gc
import os
import random
import sqlite3
import tracemalloc
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import quote

from deck_support import HOUR, MIN, NOW, CollectReaderCase, fresh_messages, iso
from codeteam2.deck.collect._epoch import _epoch
from codeteam2.deck.collect._messages import _messages
from codeteam2.store import RUNTIME


def at(text):
    """An ISO time's epoch seconds, or None for a time that does not parse."""
    try:
        return dt.datetime.fromisoformat(text).timestamp()
    except (TypeError, ValueError):
        return None


def top5(counts):
    return [[name, n] for name, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]


def read_rows(path):
    """(every non-RUNTIME row in id order, the newest id of any kind), opened as the deck opens the database:
    immutable with no -wal file, so the recount never adds -wal or -shm files."""
    mode = "mode=ro" if Path(f"{path}-wal").exists() else "mode=ro&immutable=1"
    db = sqlite3.connect(f"file:{quote(str(Path(path).resolve()))}?{mode}", uri=True)
    try:
        rows = db.execute("SELECT id, ts, sender, kind, recipient, target, body, state, delivered_at, ride FROM messages "
                          "WHERE kind != ? ORDER BY id", (RUNTIME,)).fetchall()
        return rows, db.execute("SELECT COALESCE(MAX(id), 0) FROM messages").fetchone()[0]
    finally:
        db.close()


def target_entry(by_target, name):
    return by_target.setdefault(name, {"waiting": 0, "held": 0, "delivered_today": 0, "oldest_waiting_ts": None,
                                       "broadcasts": 0, "oldest_mail_ts": None})


def in_margin(ts, delivered_at, since):
    """Inside the deck's SQL text margin: ts or delivered_at, as text, at or after since."""
    return ts >= since or (delivered_at is not None and delivered_at >= since)


def count_window_row(counts, row, now, midnight):
    _, ts, sender, _, recipient, name, _, state, delivered_at, _ = row
    t = at(ts)
    if t is not None and now - t < 86400:
        counts["hourly"][23 - int(max(now - t, 0) // 3600)] += 1
    if t is not None and t >= midnight:
        counts["senders"][sender] = counts["senders"].get(sender, 0) + 1
        counts["recipients"][recipient] = counts["recipients"].get(recipient, 0) + 1
        counts["broadcasts"] += recipient.lower() == "all"
    if state == "delivered" and (at(delivered_at or ts) or 0) >= midnight:
        counts["delivered"] += 1
        target_entry(counts["by_target"], name)["delivered_today"] += 1


def window_counts(rows, now):
    """The day's counts over the rows inside the margin (3 hours before the earlier of local midnight and
    now - 24 h): hourly over the last 24 hours oldest first; from local midnight the senders, recipients, broadcasts
    (to all, any case) and deliveries, the deliveries also per target."""
    midnight = dt.datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    since = dt.datetime.fromtimestamp(min(midnight, now - 86400) - 3 * HOUR).strftime("%Y-%m-%dT%H:%M:%S")
    counts = {"hourly": [0] * 24, "senders": {}, "recipients": {}, "broadcasts": 0, "delivered": 0, "by_target": {}}
    for row in rows:
        if in_margin(row[1], row[8], since):
            count_window_row(counts, row, now, midnight)
    return counts


def waiting_counts(rows, by_target):
    """Queued and held non-ride mail of any age, in id order: the totals, and per target its counts, its oldest
    waiting time and, leaving out broadcasts (messages to all, any case), its oldest mail."""
    totals = {"queued": 0, "held": 0, "broadcasts_waiting": 0}
    for _, ts, _, _, recipient, name, _, state, _, ride in rows:
        if ride or state not in ("queued", "held"):
            continue
        entry = target_entry(by_target, name)
        entry["waiting"] += 1
        entry["held"] += state == "held"
        entry["oldest_waiting_ts"] = entry["oldest_waiting_ts"] or ts
        broadcast = recipient.lower() == "all"
        entry["broadcasts"] += broadcast
        totals["broadcasts_waiting"] += broadcast
        if not broadcast:
            entry["oldest_mail_ts"] = entry["oldest_mail_ts"] or ts
        totals[state] += 1
    return totals


def recent_list(rows):
    """The newest 200 messages, newest first, each text the body's first 400 characters on one line cut to 80."""
    return [{"id": i, "ts": ts, "sender": sender, "kind": kind, "recipient": recipient, "target": name,
             "text": " ".join(body[:400].split())[:80]}
            for i, ts, sender, kind, recipient, name, body, _, _, _ in reversed(rows)][:200]


def recount(path, now):
    """The summary the deck shows for messages.db, recounted from every row at once with no cache and nothing from
    collect/. RUNTIME commands count nowhere; last is the newest 10 of recent."""
    rows, max_id = read_rows(path)
    counts = window_counts(rows, now)
    waiting = waiting_counts(rows, counts["by_target"])
    recent = recent_list(rows)
    hourly = counts["hourly"]
    return {"hourly": hourly, "last_hour": hourly[23], "top_senders": top5(counts["senders"]),
            "top_recipients": top5(counts["recipients"]), "broadcasts_today": counts["broadcasts"], **waiting,
            "delivered_today": counts["delivered"], "last": [dict(r) for r in recent[:10]], "recent": recent,
            "by_target": counts["by_target"], "max_id": max_id}


class CollectTests(CollectReaderCase):
    """The incremental summary equals a full recount; it stays small in memory, after one insert parses at most 20
    rows, and opens no unchanged database."""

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
        self.assertEqual(result, recount(path, ctx.now))
        self.assertEqual((result["held"], result["queued"], sum(result["hourly"])), (1, 1, 0))
        store.db.execute("UPDATE messages SET state='dropped' WHERE id=?", (old,))
        ctx.now += MIN
        result = _messages(ctx, path)
        self.assertEqual(result, recount(path, ctx.now))
        self.assertNotIn("old", result["by_target"])

        returning = store.add("general", "sender", "REQUEST", "person", "returning", "clock rewind")
        store.db.execute("UPDATE messages SET ts=?, delivered_at=?, state='delivered' WHERE id=?",
                         (iso(midnight - 25 * HOUR), iso(midnight - 25 * HOUR), returning))
        self.assertEqual(_messages(ctx, path), recount(path, ctx.now))
        ctx.now = midnight - 2 * HOUR
        result = _messages(ctx, path)
        self.assertEqual(result, recount(path, ctx.now))
        self.assertGreaterEqual(sum(result["hourly"]), 1)

        ctx.now = NOW - 10 * HOUR
        rng = random.Random(52733)
        ids = []
        for step in range(320):
            ctx.now += -4 * HOUR if step == 150 else 11 * MIN
            if step % 2 == 0 or not ids:
                kind = ("RUNTIME", "ANSWER", "REQUEST", "NOTE")[step % 8 // 2]
                mid = store.add("general", rng.choice(("alpha", "beta", "gamma")), kind,
                                rng.choice(("all", "ALL", "All", "person")),
                                rng.choice(("a", "b", "c")), f"message {step}\n  body", ride=step % 6 == 2)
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
            expected = recount(path, ctx.now)
            self.assertEqual(_messages(ctx, path), expected, f"warm step {step}")
            self.assertEqual(fresh_messages(path, ctx.now), expected, f"fresh step {step}")

        store.db.close()
        for step, count in (("replaced", 8), ("rows vanished", 1)):
            replacement = self.root / f"{count}.db"
            other = Store(replacement)
            for i in range(count):
                other.add("general", "replacement", "REQUEST", "all", "a", f"replacement {i}")
            other.db.close()
            os.replace(replacement, path)
            ctx.now += MIN
            self.assertEqual(_messages(ctx, path), recount(path, ctx.now), step)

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

            # Separate tracing runs count the same returned summary in each; subtracting the recount's retained
            # allocations isolates the cache overhead, including rows held beyond the newest 200.
            gc.collect()
            tracemalloc.start()
            try:
                expected = recount(path, NOW)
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
        with patch("codeteam2.deck.collect._mail_summary._epoch", wraps=_epoch) as parse:
            result = _messages(ctx, path)
        self.assertLessEqual(parse.call_count, 20)
        self.assertEqual(result, recount(path, ctx.now))

    def test_incremental_messages_reuse_same_object_without_opening_unchanged_db(self):
        path, _, _ = self._mail()
        ctx = SimpleNamespace(now=NOW, cache=self.c.Cache())
        first = _messages(ctx, path)
        ctx.now += 1
        with patch("codeteam2.deck.collect._messages.sqlite3.connect", side_effect=AssertionError("database opened")):
            second = _messages(ctx, path)
        self.assertIs(second, first)
