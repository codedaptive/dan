"""Tests for codeteam2.deck.collect: each reader over fixture files, the build queue's job files, queue.toml and
runner record, the disk scanner, the readers that follow a growing file, the Cache across refreshes, the status-line
records, broadcasts, team manifests, and collect() end to end over a fixture team folder.

Every path is a tempdir fixture, herdr is a fake and ps is text: no live team, no herdr, no git, no network.
collect is imported inside each class's setUp, so a class whose module is missing fails on its own.
"""
import builtins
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


def epoch(text):
    return dt.datetime.fromisoformat(text).timestamp()


def put_job(queue, name, row):
    """Writes row as <name>.json under queue, as the runner does. The deck only reads it."""
    queue.mkdir(parents=True, exist_ok=True)
    path = queue / f"{name}.json"
    path.write_text(json.dumps(row))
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


RUNNER_FIELDS = {"pid": 111, "beat": NOW - 5, "budget": 6, "used": 1.5, "load": 2.0, "load_max": 36, "swap": 0.1,
                 "swap_max": 0.9, "load_hold": False, "swap_hold": False}


def write_runner(path, **fields):
    """queue-runner.json as the runner writes it (RUNNER_FIELDS, with the given fields replaced)."""
    path.write_text(json.dumps({**RUNNER_FIELDS, **fields}))
    return path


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

    def _transcript(self, rel):
        path = self.root / "projects" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}\n")
        return path

    def test_parse_etime_reads_mm_ss_hh_mm_ss_and_days(self):
        self.assertEqual(self.c.parse_etime("05:30"), 330)
        self.assertEqual(self.c.parse_etime("01:02:03"), 3723)
        self.assertEqual(self.c.parse_etime("2-03:04:05"), 183845)

    def test_read_ps_skips_the_header_and_bad_lines(self):
        ps = self.c.read_ps(
            "  PID     ELAPSED ARGS\n"
            " 1201       05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
            " 1202  1-02:00:00 /bin/zsh -l\n"
            " nonsense here\n")
        self.assertEqual(sorted(ps), [1201, 1202])
        self.assertEqual(ps[1201]["etime_s"], 330)
        self.assertEqual(ps[1201]["args"], "cargo build --manifest-path /a/wt/Cargo.toml")
        self.assertEqual(ps[1202]["etime_s"], 93600)

    def test_build_procs_matches_the_worktree_path_and_not_a_longer_name(self):
        ps = self.c.read_ps(
            "  PID ELAPSED ARGS\n"
            " 1201 05:30 cargo build --manifest-path /a/wt/Cargo.toml\n"
            " 1202 00:10 rustc --crate-name x /a/wt2/src/lib.rs\n"
            " 1203 02:00 make -C /a/wt\n"
            " 1204 01:00 cargo test /a/wt --release\n")
        procs = self.c.build_procs(ps, "/a/wt")
        self.assertEqual(sorted(p["pid"] for p in procs), [1201, 1203, 1204])
        self.assertEqual(next(p for p in procs if p["pid"] == 1201)["etime_s"], 330)

    def test_tail_records_drops_the_partial_first_line(self):
        path = self.root / "log.jsonl"
        lines = [json.dumps({"i": i, "pad": "x" * 40}) for i in range(10)]
        path.write_text("\n".join(lines) + "\n")
        # A window that starts 5 bytes before the start of record 7: the cut record 6 is dropped.
        window = sum(len(x) + 1 for x in lines[7:]) + 5
        self.assertEqual([r["i"] for r in self.c.tail_records(path, nbytes=window)], [7, 8, 9])

    def test_tail_records_is_empty_when_unreadable(self):
        self.assertEqual(self.c.tail_records(self.root / "missing.jsonl"), [])

    def test_team_state_is_halted_up_down_or_unknown(self):
        cases = {"up": ["v2/up"], "down": ["v2/down"], "HALTED": ["v2/up", "HALTED"], "?": []}
        for want, files in cases.items():
            home = self.root / f"team-{want}" / "team"
            for rel in files:
                (home / rel).parent.mkdir(parents=True, exist_ok=True)
                (home / rel).touch()
            with self.subTest(want=want):
                self.assertEqual(self.c.team_flags(home, NOW)["state"], want)

    def test_heartbeat_age_is_the_file_age_and_none_when_missing(self):
        home = self.root / "team"
        (home / "v2").mkdir(parents=True)
        (home / "v2" / "up").touch()
        (home / "v2" / "heartbeat").write_text(str(int(NOW - 10)))
        self.assertEqual(self.c.team_flags(home, NOW)["heartbeat_age_s"], 10)
        (home / "v2" / "heartbeat").unlink()
        self.assertIsNone(self.c.team_flags(home, NOW)["heartbeat_age_s"])

    def test_transcript_path_uses_the_recorded_file_when_it_is_the_session_transcript(self):
        recorded = self.root / "elsewhere" / "s1.jsonl"
        recorded.parent.mkdir()
        recorded.write_text("{}\n")
        rec = {"sid": "s1", "transcript": str(recorded)}
        self.assertEqual(Path(self.c.transcript_path(rec, self.root / "projects")), recorded)

    def test_transcript_path_ignores_a_recorded_file_named_for_another_session(self):
        other = self.root / "elsewhere" / "other.jsonl"
        other.parent.mkdir()
        other.write_text("{}\n")
        mine = self._transcript("proj/s1.jsonl")
        rec = {"sid": "s1", "transcript": str(other)}
        self.assertEqual(Path(self.c.transcript_path(rec, self.root / "projects")), mine)

    def test_transcript_path_falls_back_to_the_projects_folders(self):
        mine = self._transcript("proj/s1.jsonl")
        self.assertEqual(Path(self.c.transcript_path({"sid": "s1"}, self.root / "projects")), mine)

    def test_transcript_path_is_none_without_a_transcript(self):
        self.assertIsNone(self.c.transcript_path({"sid": "s9"}, self.root / "projects"))

    def test_transcript_path_never_writes_the_record(self):
        self._transcript("proj/s1.jsonl")
        rec = {"sid": "s1"}
        self.c.transcript_path(rec, self.root / "projects")
        self.assertEqual(rec, {"sid": "s1"})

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

    def _assert_message_cache_memory(self, old_count, recent_count, limit):
        from codeteam2.store import Store

        path = self.root / "memory.db"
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
        self.assertEqual(result, expected)
        self.assertLess(retained - baseline, limit,
                        f"cache beyond summary: {retained - baseline} bytes; retained={retained}, "
                        f"baseline={baseline}, limit={limit}, old={old_count}, recent={recent_count}")

    def test_incremental_messages_cache_does_not_retain_old_delivered_rows(self):
        self._assert_message_cache_memory(5000, 20, 200_000)

    def test_incremental_messages_cache_is_compact_for_in_window_rows(self):
        self._assert_message_cache_memory(0, 2000, 2000 * 600)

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

    def test_messages_hourly_counts_the_last_24_hours_oldest_first(self):
        path, _, _ = self._mail()
        m = self.c.read_messages(path, NOW)
        self.assertEqual(len(m["hourly"]), 24)
        self.assertEqual(sum(m["hourly"]), 4)      # the 29 h old message and the runtime command are out
        self.assertEqual(m["hourly"][23], 2)       # direct and broadcast: the last hour
        self.assertEqual(m["hourly"][22], 1)       # queued, 110 min ago
        self.assertEqual(m["hourly"][21], 1)       # held, 150 min ago
        self.assertEqual(m["last_hour"], 2)

    def test_messages_today_counts_and_top_senders(self):
        path, _, _ = self._mail()
        m = self.c.read_messages(path, NOW)
        self.assertEqual(m["queued"], 1)
        self.assertEqual(m["held"], 1)
        self.assertEqual(m["delivered_today"], 2)
        self.assertEqual(m["broadcasts_today"], 1)
        top = [list(x) for x in m["top_senders"]]
        self.assertEqual(top[0], ["Orc", 2])
        self.assertNotIn("Old", [name for name, _ in top])

    def test_messages_last_ten_are_newest_first_with_text_cut_to_80(self):
        path, ids, _ = self._mail()
        m = self.c.read_messages(path, NOW)
        self.assertEqual([r["id"] for r in m["last"]],
                         [ids[k] for k in ("broadcast", "direct", "queued", "held", "old")])
        direct = next(r for r in m["last"] if r["id"] == ids["direct"])
        self.assertLessEqual(len(direct["text"]), 80)
        self.assertNotIn("\n", direct["text"])
        self.assertTrue(direct["text"].startswith("line one line two"), direct["text"])

    def test_messages_by_target_give_waiting_held_and_delivered_today(self):
        path, _, _ = self._mail()
        by = self.c.read_messages(path, NOW)["by_target"]
        self.assertEqual(by["a"]["waiting"], 1)
        self.assertEqual(by["a"]["held"], 0)
        self.assertEqual(by["a"]["delivered_today"], 0)
        self.assertEqual(epoch(by["a"]["oldest_waiting_ts"]), NOW - 110 * MIN)
        self.assertEqual(by["b"]["waiting"], 1)
        self.assertEqual(by["b"]["held"], 1)
        self.assertEqual(epoch(by["b"]["oldest_waiting_ts"]), NOW - 150 * MIN)
        self.assertEqual(by["orc"]["waiting"], 0)
        self.assertEqual(by["orc"]["delivered_today"], 2)
        self.assertIsNone(by["orc"]["oldest_waiting_ts"])

    def test_runtime_commands_are_not_counted(self):
        path, ids, _ = self._mail()
        m = self.c.read_messages(path, NOW)
        self.assertNotIn(ids["runtime"], [r["id"] for r in m["last"]])
        self.assertEqual(m["queued"], 1)
        self.assertEqual(m["by_target"]["a"]["waiting"], 1)

    def test_max_id_moves_when_mail_arrives(self):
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

    def test_an_unreadable_messages_database_gives_none(self):
        path = self.root / "bad" / "messages.db"
        path.parent.mkdir()
        path.write_bytes(b"not a database" * 200)
        self.assertIsNone(self.c.read_messages(path, NOW))

    def test_a_missing_messages_database_gives_none_and_is_not_created(self):
        path = self.root / "empty" / "messages.db"
        path.parent.mkdir()
        self.assertIsNone(self.c.read_messages(path, NOW))
        self.assertFalse(path.exists())

    def _metrics_row(self, sid, used, cost=1.0, ts=NOW - 60, top_level=True):
        raw = {"session_id": sid, "model": {"id": "claude-x"}, "effort": {"level": "high"},
               "context_window": {"used_percentage": used, "context_window_size": 1000000},
               "cost": {"total_cost_usd": cost},
               "prompt_cache": {"warm": True, "expires_at": NOW + 1200, "hit_ratio": 0.93}}
        row = {"ts": iso(ts), "cwd": "/t/repo-tessa", "raw": raw}
        if top_level:
            row["session_id"] = sid
        return row

    def test_read_metrics_gives_the_last_record_of_the_session(self):
        path = self.root / "repo-tessa.jsonl"
        write_jsonl(path, [self._metrics_row("s1", 30.0, ts=NOW - 600),
                           self._metrics_row("s1", 42.5, cost=3.25, ts=NOW - 60)])
        got = self.c.read_metrics(path, "s1")
        self.assertEqual(got["used_pct"], 42.5)
        self.assertEqual(got["window"], 1000000)
        self.assertEqual(got["cost_usd"], 3.25)
        self.assertTrue(got["cache_warm"])
        self.assertEqual(got["cache_expires_at"], NOW + 1200)
        self.assertEqual(got["hit_ratio"], 0.93)
        self.assertEqual(got["model"], "claude-x")
        self.assertEqual(got["effort"], "high")
        self.assertIn("ts", got)

    def test_read_metrics_ignores_a_later_record_of_another_session(self):
        path = self.root / "repo-tessa.jsonl"
        write_jsonl(path, [self._metrics_row("s1", 42.5), self._metrics_row("s2", 99.0)])
        self.assertEqual(self.c.read_metrics(path, "s1")["used_pct"], 42.5)
        self.assertEqual(self.c.read_metrics(path, "s2")["used_pct"], 99.0)

    def test_read_metrics_also_matches_the_session_id_inside_raw(self):
        path = self.root / "repo-tessa.jsonl"
        write_jsonl(path, [self._metrics_row("s3", 12.0, top_level=False)])
        self.assertEqual(self.c.read_metrics(path, "s3")["used_pct"], 12.0)

    def test_read_metrics_is_none_when_the_session_has_no_record(self):
        path = self.root / "repo-tessa.jsonl"
        write_jsonl(path, [self._metrics_row("s1", 42.5)])
        self.assertIsNone(self.c.read_metrics(path, "zz"))
        self.assertIsNone(self.c.read_metrics(self.root / "missing.jsonl", "s1"))

    def test_count_compactions_counts_the_boundaries_of_a_small_transcript(self):
        path = self.root / "small.jsonl"
        boundary = {"type": "system", "subtype": "compact_boundary"}
        write_jsonl(path, [boundary, {"type": "user", "message": {"content": "hi"}}, boundary])
        count, partial = self.c.count_compactions(path)
        self.assertEqual(count, 2)
        self.assertFalse(partial)

    def test_count_compactions_reads_only_the_tail_of_a_large_transcript(self):
        path = self.root / "big.jsonl"
        boundary = {"type": "system", "subtype": "compact_boundary"}
        filler = {"type": "user", "message": {"content": "x" * 200}}
        write_jsonl(path, [boundary] + [filler] * 1500 + [boundary])
        count, partial = self.c.count_compactions(path)
        self.assertEqual(count, 1)       # the boundary at the top is past the last 64 KB
        self.assertTrue(partial)

    def _tool(self, name, tool_input=None):
        return {"type": "assistant",
                "message": {"content": [{"type": "tool_use", "name": name, "input": tool_input or {}}]}}

    def test_recent_tools_are_the_last_n_tool_uses(self):
        rows = [self._tool(f"t{i}") for i in range(7)] + [{"type": "user", "message": {"content": "ok"}}]
        names = [t["name"] for t in self.c.recent_tools(rows, n=5)]
        self.assertEqual(len(names), 5)
        self.assertEqual(sorted(names), ["t2", "t3", "t4", "t5", "t6"])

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

    def test_recent_tools_stops_before_older_records_and_blocks(self):
        # A full walk reaches these sentinels even if it slices the same last two calls afterward.
        class Unvisited(dict):
            def get(self, key, default=None):
                raise AssertionError(f"visited older item: {key}")

        expected = [{"name": "Read", "summary": "/tmp/a"}, {"name": "Bash", "summary": "pwd"}]
        records = [Unvisited(type="assistant"), self._tool("Read", {"file_path": "/tmp/a"}),
                   self._tool("Bash", {"command": "pwd"})]
        with self.subTest(boundary="record"):
            self.assertEqual(self.c.recent_tools(records, 2), expected)

        records = [{"type": "assistant", "message": {"content": [
            Unvisited(type="tool_use"),
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/tmp/a"}},
            {"type": "tool_use", "name": "Bash", "input": {"command": "pwd"}},
        ]}}]
        with self.subTest(boundary="block"):
            self.assertEqual(self.c.recent_tools(records, 2), expected)

    def test_recent_tools_summary_is_the_first_60_characters_of_its_input(self):
        rows = [self._tool("Bash", {"command": "c" * 100}), self._tool("Read", {"file_path": "/a/b.py"}),
                self._tool("Glob", {})]
        by = {t["name"]: t["summary"] for t in self.c.recent_tools(rows, n=5)}
        self.assertEqual(by["Bash"], "c" * 60)
        self.assertEqual(by["Read"], "/a/b.py")
        self.assertEqual(by["Glob"], "")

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

    def test_read_subagents_lists_running_agents_and_recently_finished_ones(self):
        ids = {a["id"] for a in self.c.read_subagents(self._subagents(), NOW)}
        self.assertEqual(ids, {"a1", "b2", "c3"})

    def test_read_subagents_gives_a_running_agents_fields(self):
        a1 = next(a for a in self.c.read_subagents(self._subagents(), NOW) if a["id"] == "a1")
        self.assertEqual(a1["type"], "coder")
        self.assertEqual(a1["description"], "port the parser")
        self.assertEqual(a1["depth"], 2)
        self.assertIsNone(a1["parent"])
        self.assertFalse(a1["finished"])
        self.assertEqual(a1["worktree"], "/t/wt-a")
        self.assertEqual(a1["last_write"], NOW - 30)
        self.assertEqual(a1["last_state"], "in-turn")
        self.assertEqual(a1["tokens"], 122)

    def test_read_subagents_reads_an_ended_turn_and_defaults_depth_and_parent(self):
        b2 = next(a for a in self.c.read_subagents(self._subagents(), NOW) if a["id"] == "b2")
        self.assertEqual(b2["last_state"], "ended")
        self.assertEqual(b2["depth"], 1)
        self.assertEqual(b2["parent"], "a1")
        self.assertIsNone(b2["worktree"])

    def test_read_subagents_gives_a_finished_agent_its_write_time(self):
        c3 = next(a for a in self.c.read_subagents(self._subagents(), NOW) if a["id"] == "c3")
        self.assertTrue(c3["finished"])
        self.assertEqual(c3["last_write"], NOW - 100)

    def test_git_dir_is_the_dot_git_folder(self):
        wt = self.root / "wt"
        (wt / ".git").mkdir(parents=True)
        self.assertEqual(Path(self.c.git_dir(wt)), wt / ".git")

    def test_git_dir_follows_a_dot_git_file(self):
        wt = self.root / "wt2"
        wt.mkdir()
        real = self.root / "main" / ".git" / "worktrees" / "wt2"
        (wt / ".git").write_text(f"gitdir: {real}\n")
        # git_dir resolves symlinks (macOS temp folders live under /private/var): compare resolved paths
        self.assertEqual(Path(self.c.git_dir(wt)).resolve(), real.resolve())

    def test_git_dir_is_none_without_git(self):
        self.assertIsNone(self.c.git_dir(self.root / "plain"))

    def _holder_file(self, name="codeteam-warm.lock", pid=4242, since=NOW - 90):
        path = self.root / name
        path.write_text(json.dumps({"pid": pid, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt",
                                    "tool": "cargo", "since": int(since)}))
        return path

    def test_read_holder_of_a_live_pid_is_held_with_its_fields(self):
        got = self.c.read_holder(self._holder_file(), {4242})
        self.assertEqual(got["state"], "held")
        self.assertEqual(got["pid"], 4242)
        self.assertEqual(got["team"], "tessa")
        self.assertEqual(got["session"], "Coord-a")
        self.assertEqual(got["worktree"], "/t/wt")
        self.assertEqual(got["tool"], "cargo")
        self.assertEqual(got["since"], int(NOW - 90))

    def test_read_holder_of_a_dead_pid_is_free(self):
        self.assertEqual(self.c.read_holder(self._holder_file(), set())["state"], "free")

    def test_read_holder_is_question_mark_when_empty_old_format_or_unreadable(self):
        empty = self.root / "empty"
        empty.write_text("")
        old = self.root / "old"
        old.write_text("4242 cargo build\n")
        unreadable = self.root / "unreadable"
        unreadable.mkdir()
        for path in (empty, old, unreadable):
            with self.subTest(path=path.name):
                self.assertEqual(self.c.read_holder(path, {4242})["state"], "?")

    def test_reading_a_holder_leaves_its_bytes_and_mtime_alone(self):
        path = self._holder_file()
        os.utime(path, (NOW - 90, NOW - 90))
        before = (path.read_bytes(), path.stat().st_mtime_ns)
        self.c.read_holder(path, {4242})
        self.c.read_holder(path, set())
        self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before)

    def _worktree(self):
        wt = self.root / "wt"
        (wt / ".git").mkdir(parents=True, exist_ok=True)
        return wt

    def _warm_lock(self, wt, text, mtime=None):
        path = wt / ".git" / "codeteam-warm.lock"
        path.write_text(text)
        if mtime is not None:
            os.utime(path, (mtime, mtime))

    def test_read_warm_is_none_without_a_lock(self):
        self.assertIsNone(self.c.read_warm(self._worktree(), {777}, NOW))

    def test_read_warm_with_a_live_holder_is_held_with_elapsed_time(self):
        wt = self._worktree()
        self._warm_lock(wt, json.dumps({"pid": 777, "team": "tessa", "session": None, "worktree": str(wt),
                                        "tool": "warm", "since": int(NOW - 100)}))
        got = self.c.read_warm(wt, {777}, NOW)
        self.assertEqual(got["state"], "held")
        self.assertEqual(got["elapsed_s"], 100)

    def test_read_warm_with_a_dead_holder_is_none(self):
        wt = self._worktree()
        self._warm_lock(wt, json.dumps({"pid": 777, "team": "tessa", "session": None, "worktree": str(wt),
                                        "tool": "warm", "since": int(NOW - 100)}))
        self.assertIsNone(self.c.read_warm(wt, set(), NOW))

    def test_read_warm_empty_and_older_than_840_seconds_is_none(self):
        wt = self._worktree()
        self._warm_lock(wt, "", mtime=NOW - 900)
        self.assertIsNone(self.c.read_warm(wt, set(), NOW))

    def test_read_warm_empty_and_newer_than_840_seconds_is_question_mark(self):
        wt = self._worktree()
        self._warm_lock(wt, "", mtime=NOW - 60)
        self.assertEqual(self.c.read_warm(wt, set(), NOW)["state"], "?")


class QueueReadTests(unittest.TestCase):
    """read_job and read_queue over job files and a queue.toml written as fixtures. The deck only reads: a job file is
    never changed, and one it cannot read is counted as unknown, never raised."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.queue = self.root / "run" / "queue"
        self.config = self.root / "run" / "queue.toml"
        self.queue.mkdir(parents=True)
        self.config.write_text(QUEUE_TOML)
        clear_queue_env(self)

    def read(self, alive=frozenset({111})):
        return self.c.read_queue(self.queue, self.config, alive, NOW)

    def test_read_job_gives_each_of_the_four_states(self):
        for state in ("queued", "running", "done", "broken"):
            with self.subTest(state=state):
                path = put_job(self.queue, "t1", job("t1", state=state))
                self.assertEqual(self.c.read_job(path)["state"], state)

    def test_read_job_gives_each_of_the_four_classes(self):
        for cls in ("full", "post", "pre", "dev"):
            with self.subTest(cls=cls):
                path = put_job(self.queue, "t1", job("t1", cls=cls))
                self.assertEqual(self.c.read_job(path)["class"], cls)

    def test_read_job_keeps_the_listed_fields_and_never_env_or_command(self):
        path = put_job(self.queue, "t1", job(
            "t1", cls="post", state="running", kind="run", key="k1", worktree="/t/wt", team="tessa", session="Coord-a",
            submitted=NOW - 300, started=NOW - 60, pid=111, cost=2.5, estimated_start=None,
            env={"ZONE_TOKEN": "env-marker-4417"}, command="make zone-test-one DIR=cmd-marker-9021",
            zone_extra="not listed"))
        got = self.c.read_job(path)
        self.assertEqual(
            {k: got[k] for k in ("ticket", "class", "key", "worktree", "team", "session", "submitted", "started",
                                 "pid", "state", "cost")},
            {"ticket": "t1", "class": "post", "key": "k1", "worktree": "/t/wt", "team": "tessa", "session": "Coord-a",
             "submitted": NOW - 300, "started": NOW - 60, "pid": 111, "state": "running", "cost": 2.5})
        self.assertEqual(got.get("kind"), "run")
        for absent in ("env", "command", "zone_extra"):
            self.assertNotIn(absent, got)
        self.assertNotIn("env-marker-4417", json.dumps(got))
        self.assertNotIn("cmd-marker-9021", json.dumps(got))

    def test_read_job_is_none_for_a_file_of_unknown_shape_or_unreadable_bytes(self):
        texts = {"state.json": json.dumps(job("t1", state="stuck")).encode(),
                 "class.json": json.dumps(job("t1", cls="gold")).encode(),
                 "list.json": b"[1, 2]",
                 "empty.json": b"",
                 "half.json": b'{"ticket": "t1", "sta',
                 "latin.json": b"\xff\xfe\x00{"}
        for name, data in texts.items():
            with self.subTest(name=name):
                path = self.queue / name
                path.write_bytes(data)
                self.assertIsNone(self.c.read_job(path))
        with self.subTest(name="x.json"):
            (self.queue / "x.json").mkdir()
            self.assertIsNone(self.c.read_job(self.queue / "x.json"))

    def test_read_job_turns_a_non_numeric_time_or_cost_and_a_bool_or_string_pid_into_none(self):
        for field, value in (("started", "soon"), ("submitted", True), ("cost", "2.5"), ("estimated_start", False),
                             ("pid", True), ("pid", "4242")):
            with self.subTest(field=field, value=value):
                path = put_job(self.queue, "t1", job("t1", state="running", **{field: value}))
                self.assertIsNone(self.c.read_job(path)[field])

    def test_read_job_copies_position_hold_and_kind_and_gives_none_for_a_value_of_the_wrong_type(self):
        got = self.c.read_job(put_job(self.queue, "t1", job("t1", position=2, hold="warm", kind="slot")))
        self.assertEqual((got.get("position"), got.get("hold"), got.get("kind")), (2, "warm", "slot"))
        for field, value in (("position", True), ("position", "2"), ("position", 1.5), ("hold", True),
                             ("hold", ["warm"]), ("kind", 5)):
            with self.subTest(field=field, value=value):
                got = self.c.read_job(put_job(self.queue, "t1", job("t1", **{field: value})))
                self.assertIsNone(got.get(field))

    def test_read_job_takes_the_ticket_from_the_file_name_when_the_file_has_none_or_a_non_text_one(self):
        path = self.queue / "t7.json"
        for row in ({"class": "full", "state": "queued"}, {"ticket": 5, "class": "full", "state": "queued"}):
            with self.subTest(row=row):
                path.write_text(json.dumps(row))
                self.assertEqual(self.c.read_job(path)["ticket"], "t7")

    def test_queued_jobs_are_ordered_by_the_position_the_file_gives_and_it_is_passed_through(self):
        put_job(self.queue, "t-late", job("t-late", submitted=NOW - 10, position=1))
        put_job(self.queue, "t-early", job("t-early", submitted=NOW - 300, position=5))
        queued = queue_class(self.read(), "full")["queued"]
        self.assertEqual(tickets(queued), ["t-late", "t-early"])
        self.assertEqual([q["position"] for q in queued], [1, 5])
        self.assertEqual([q["waiting_s"] for q in queued], [10, 300])

    def test_no_position_goes_after_the_positioned_then_submit_time_then_ticket(self):
        put_job(self.queue, "p2", job("p2", submitted=None, position=2))
        put_job(self.queue, "p1", job("p1", submitted=NOW - 10, position=1))
        put_job(self.queue, "n-b", job("n-b", submitted=NOW - 50))
        put_job(self.queue, "n-a", job("n-a", submitted=NOW - 50))
        put_job(self.queue, "n-z", job("n-z", submitted=None))
        queued = queue_class(self.read(), "full")["queued"]
        self.assertEqual(tickets(queued), ["p1", "p2", "n-a", "n-b", "n-z"])
        self.assertEqual([q["position"] for q in queued], [1, 2, None, None, None])
        self.assertIsNone(queued[4]["waiting_s"])

    def test_running_jobs_give_how_long_they_have_run_oldest_start_first(self):
        put_job(self.queue, "r-new", job("r-new", state="running", started=NOW - 60, pid=111))
        put_job(self.queue, "r-old", job("r-old", state="running", started=NOW - 600, pid=111))
        put_job(self.queue, "r-none", job("r-none", state="running", pid=111))
        running = queue_class(self.read(), "full")["running"]
        self.assertEqual(tickets(running), ["r-old", "r-new", "r-none"])
        self.assertEqual([r["running_s"] for r in running], [600, 60, None])

    def test_a_running_job_whose_pid_is_not_alive_is_flagged_and_its_file_is_left_alone(self):
        dead = put_job(self.queue, "r-dead", job("r-dead", state="running", started=NOW - 60, pid=4242))
        put_job(self.queue, "r-live", job("r-live", state="running", started=NOW - 30, pid=111))
        os.utime(dead, (NOW - 900, NOW - 900))
        before = (dead.read_bytes(), dead.stat().st_mtime_ns)
        running = {r["ticket"]: r for r in queue_class(self.read(alive={111}), "full")["running"]}
        self.assertIs(running["r-dead"]["pid_alive"], False)
        self.assertIs(running["r-live"]["pid_alive"], True)
        self.assertEqual((dead.read_bytes(), dead.stat().st_mtime_ns), before)

    def test_a_running_job_with_no_pid_is_not_alive(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60))
        self.assertIs(queue_class(self.read(), "full")["running"][0]["pid_alive"], False)

    def test_pid_alive_is_none_when_the_process_list_is_unknown(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=111))
        self.assertIsNone(queue_class(self.read(alive=None), "full")["running"][0]["pid_alive"])

    def test_estimated_start_is_shown_as_the_file_says_null_or_set(self):
        put_job(self.queue, "q-null", job("q-null", submitted=NOW - 60, estimated_start=None))
        put_job(self.queue, "q-set", job("q-set", submitted=NOW - 30, estimated_start=NOW + 300))
        queued = {q["ticket"]: q for q in queue_class(self.read(), "full")["queued"]}
        self.assertIsNone(queued["q-null"]["estimated_start"])
        self.assertEqual(queued["q-set"]["estimated_start"], NOW + 300)

    def test_the_classes_come_in_full_post_pre_dev_order_whatever_the_files_say(self):
        put_job(self.queue, "d1", job("d1", cls="dev", submitted=NOW - 10))
        put_job(self.queue, "p1", job("p1", cls="pre", submitted=NOW - 10))
        got = self.read()
        self.assertEqual([c["class"] for c in got["classes"]], ["full", "post", "pre", "dev"])
        self.assertEqual(tickets(queue_class(got, "dev")["queued"]), ["d1"])

    def test_each_class_takes_its_guaranteed_and_ceiling_from_queue_toml_and_a_dev_ceiling_of_zero_is_kept(self):
        self.assertEqual([(c.get("guaranteed"), c.get("ceiling")) for c in self.read()["classes"]],
                         [(1, 1), (1, 2), (1, 2), (1, 0)])

    def test_unreadable_empty_and_half_written_files_count_as_unknown_and_temporary_lock_and_log_names_are_skipped(self):
        put_job(self.queue, "t1", job("t1", submitted=NOW - 60))
        put_job(self.queue, ".t9", job("t9", submitted=NOW - 60))      # a dotfile: skipped, not counted
        (self.queue / ".t8.json.tmp").write_text("{")                  # the runner's temporary file: ignored
        (self.queue / "t5.json.tmp").write_text("{")                   # a *.tmp name: ignored
        (self.queue / ".lock").write_text("")
        (self.queue / ".runner.lock").write_text("")
        (self.queue / "x.log").write_text("a run job's output")         # not *.json: ignored
        (self.queue / "empty.json").write_text("")
        (self.queue / "half.json").write_text('{"ticket": "t2", "sta')
        (self.queue / "latin.json").write_bytes(b"\xff\xfe\x00")
        (self.queue / "list.json").write_text("[1, 2]")
        (self.queue / "stuck.json").write_text(json.dumps(job("t3", state="stuck")))
        (self.queue / "x.json").mkdir()
        got = self.read()
        self.assertEqual(got["unknown"], 6)
        self.assertEqual(tickets(queue_class(got, "full")["queued"]), ["t1"])

    def test_a_job_file_nested_too_deep_to_parse_is_unknown_and_never_raises(self):
        (self.queue / "x.json").write_text("[" * 200000)
        self.assertIsNone(self.c.read_job(self.queue / "x.json"))
        self.assertEqual(self.read()["unknown"], 1)

    def test_waits_count_only_jobs_started_in_the_last_24_hours(self):
        put_job(self.queue, "d1", job("d1", state="done", submitted=NOW - 1000, started=NOW - 700,
                                      finished=NOW - 650))
        put_job(self.queue, "d2", job("d2", state="done", submitted=NOW - 2000, started=NOW - 1100,
                                      finished=NOW - 1000))
        put_job(self.queue, "d-old", job("d-old", state="done", submitted=NOW - 25 * HOUR - 600,
                                         started=NOW - 25 * HOUR, finished=NOW - 25 * HOUR + 60))
        full = queue_class(self.read(), "full")
        self.assertEqual(full["waits"], {"n": 2, "median_s": 600, "max_s": 900, "window_h": 24})
        self.assertEqual((full["running"], full["queued"]), ([], []))

    def test_waits_are_kept_per_class(self):
        put_job(self.queue, "p1", job("p1", cls="post", state="done", submitted=NOW - 160, started=NOW - 100))
        got = self.read()
        self.assertEqual(queue_class(got, "post")["waits"], {"n": 1, "median_s": 60, "max_s": 60, "window_h": 24})
        self.assertEqual(queue_class(got, "full")["waits"]["n"], 0)

    def test_a_class_with_no_waits_has_no_median_or_max(self):
        self.assertEqual(queue_class(self.read(), "dev")["waits"],
                         {"n": 0, "median_s": None, "max_s": None, "window_h": 24})

    def test_a_running_job_counts_its_wait_once_it_has_started(self):
        put_job(self.queue, "r1", job("r1", state="running", submitted=NOW - 400, started=NOW - 100, pid=111))
        self.assertEqual(queue_class(self.read(), "full")["waits"]["median_s"], 300)

    def test_broken_counts_the_broken_jobs_finished_inside_the_window(self):
        put_job(self.queue, "b1", job("b1", state="broken", finished=NOW - 600))
        put_job(self.queue, "b2", job("b2", state="broken", finished=NOW - 25 * HOUR))
        self.assertEqual(queue_class(self.read(), "full")["broken"], 1)

    def test_a_shorter_retention_narrows_the_waits_and_broken_window_and_says_so(self):
        self.config.write_text("retention_hours = 6\n")
        put_job(self.queue, "d-in", job("d-in", state="done", submitted=NOW - 2 * HOUR - 300,
                                        started=NOW - 2 * HOUR, finished=NOW - 2 * HOUR + 60))
        put_job(self.queue, "d-out", job("d-out", state="done", submitted=NOW - 10 * HOUR - 100,
                                         started=NOW - 10 * HOUR, finished=NOW - 10 * HOUR + 60))
        put_job(self.queue, "b-in", job("b-in", state="broken", finished=NOW - 5 * HOUR))
        put_job(self.queue, "b-out", job("b-out", state="broken", finished=NOW - 7 * HOUR))
        full = queue_class(self.read(), "full")
        self.assertEqual(full["waits"], {"n": 1, "median_s": 300, "max_s": 300, "window_h": 6})
        self.assertEqual(full["broken"], 1)

    def test_held_counts_the_queued_jobs_of_each_class_by_their_hold(self):
        put_job(self.queue, "q1", job("q1", submitted=NOW - 50, position=1, hold="warm"))
        put_job(self.queue, "q2", job("q2", submitted=NOW - 40, position=2, hold="warm"))
        put_job(self.queue, "q3", job("q3", submitted=NOW - 30, position=3, hold="load"))
        put_job(self.queue, "q4", job("q4", submitted=NOW - 20, position=4, hold="swap"))
        put_job(self.queue, "q5", job("q5", submitted=NOW - 10, position=5, hold=None))
        put_job(self.queue, "p1", job("p1", cls="post", submitted=NOW - 10, position=1))
        got = self.read()
        self.assertEqual(queue_class(got, "full")["held"], {"warm": 2, "load": 1, "swap": 1})
        self.assertEqual(queue_class(got, "post")["held"], {"warm": 0, "load": 0, "swap": 0})

    def test_the_queue_carries_the_runner_state_from_the_runner_file_and_no_budget_in_use_or_guard_of_its_own(self):
        write_runner(self.queue.parent / "queue-runner.json", budget=8, used=4.0)
        got = self.read()
        self.assertEqual(set(got), {"state", "unknown", "runner", "classes"})
        self.assertEqual((got["runner"]["state"], got["runner"]["budget"], got["runner"]["used"]), ("live", 8, 4.0))

    def test_with_no_runner_file_the_runner_is_none_and_queue_toml_gives_no_budget_for_it(self):
        self.assertEqual(self.read()["runner"], {**{k: None for k in RUNNER_KEYS}, "state": "none"})

    def test_an_existing_queue_folder_is_state_ok(self):
        self.assertEqual(self.read()["state"], "ok")

    def test_a_missing_queue_folder_is_state_question_mark_with_four_empty_classes(self):
        got = self.c.read_queue(self.root / "nope", self.config, set(), NOW)
        self.assertEqual(got["state"], "?")
        self.assertEqual([(c["class"], c["running"], c["queued"]) for c in got["classes"]],
                         [("full", [], []), ("post", [], []), ("pre", [], []), ("dev", [], [])])


class QueueConfigTests(unittest.TestCase):
    """read_queue_config mirrors the runner's load_config, key by key, with zone's defaults: a missing, malformed,
    partial or wrong-typed queue.toml gives the default for what it does not say, and nothing raises."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "queue.toml"
        clear_queue_env(self)

    def config(self, text):
        self.path.write_text(text)
        return self.c.read_queue_config(self.path)

    def test_the_layout_is_read_as_interface_gives_it(self):
        self.assertEqual(self.config(QUEUE_TOML), {
            "retention_hours": 24,
            "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                        "pre": {"guaranteed": 1, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}})

    def test_a_missing_queue_toml_gives_zone_defaults_key_by_key(self):
        self.assertEqual(self.c.read_queue_config(self.path), ZONE_DEFAULTS)

    def test_a_malformed_queue_toml_gives_zone_defaults(self):
        self.assertEqual(self.config("retention_hours = [\n[classes\n"), ZONE_DEFAULTS)

    def test_an_unreadable_queue_toml_gives_zone_defaults(self):
        self.path.mkdir()
        self.assertEqual(self.c.read_queue_config(self.path), ZONE_DEFAULTS)
        self.path.rmdir()
        self.path.write_bytes(b"\xff\xfe\x00")
        self.assertEqual(self.c.read_queue_config(self.path), ZONE_DEFAULTS)

    def test_only_retention_and_the_class_limits_are_kept_and_top_level_budget_load_and_swap_are_not_read(self):
        cfg = self.config("budget = 99\nload_max = 3\nswap_max = 0.5\nslot_cost = 4\n")
        self.assertEqual(set(cfg), {"retention_hours", "classes"})
        self.assertEqual(cfg, ZONE_DEFAULTS)

    def test_a_partial_queue_toml_gives_what_it_says_and_zone_defaults_for_the_rest(self):
        self.assertEqual(self.config("retention_hours = 6\n[classes.pre]\nguaranteed = 2\n"), {
            "retention_hours": 6,
            "classes": {"full": {"guaranteed": 1, "ceiling": 1}, "post": {"guaranteed": 1, "ceiling": 2},
                        "pre": {"guaranteed": 2, "ceiling": 2}, "dev": {"guaranteed": 1, "ceiling": 0}}})

    def test_a_wrong_typed_value_gives_its_default_key_by_key(self):
        self.assertEqual(self.config('retention_hours = "soon"\n[classes.full]\nguaranteed = "one"\n'
                                     '[classes.post]\nceiling = [2]\n[classes.dev]\nceiling = "many"\n'),
                         ZONE_DEFAULTS)

    def test_a_numeric_string_is_read_as_the_runner_reads_it(self):
        cfg = self.config('retention_hours = "6"\n[classes.pre]\nguaranteed = "2"\n')
        self.assertEqual((cfg["retention_hours"], cfg["classes"]["pre"]["guaranteed"]), (6.0, 2))

    def test_true_is_read_as_one_as_the_runner_reads_it(self):
        self.assertEqual(self.config("retention_hours = true\n")["retention_hours"], 1.0)

    def test_a_whole_number_too_big_for_a_float_gives_its_default(self):
        big = "1" + "0" * 400
        cfg = self.config(f"retention_hours = {big}\n[classes.post]\nceiling = {big}\n")
        self.assertEqual((cfg["retention_hours"], cfg["classes"]["post"]["ceiling"]), (24, 2))

    def test_a_nan_or_infinite_value_gives_its_default(self):
        cfg = self.config("retention_hours = inf\n[classes.full]\nceiling = nan\n[classes.pre]\nguaranteed = -inf\n")
        self.assertEqual(cfg, ZONE_DEFAULTS)

    def test_non_table_classes_gives_the_class_defaults_and_keeps_the_retention(self):
        self.assertEqual(self.config("retention_hours = 6\nclasses = 3\n"),
                         {"retention_hours": 6, "classes": ZONE_DEFAULTS["classes"]})

    def test_a_non_table_class_entry_gives_that_class_its_defaults(self):
        cfg = self.config('[classes]\nfull = 3\npost = "x"\n[classes.pre]\nguaranteed = 2\n')
        self.assertEqual(cfg["classes"], {"full": {"guaranteed": 1, "ceiling": 1},
                                          "post": {"guaranteed": 1, "ceiling": 2},
                                          "pre": {"guaranteed": 2, "ceiling": 2},
                                          "dev": {"guaranteed": 1, "ceiling": 0}})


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

    def read(self, alive=frozenset({111}), now=NOW):
        return self.c.read_runner(self.path, alive, now)

    def assert_gives_no_numbers(self, got, beat_age_s):
        """Every number and hold is None (the deck invents nothing); beat_age_s is what the beat gives."""
        self.assertEqual({k: v for k, v in got.items() if k not in ("state", "pid")},
                         {**{k: None for k in RUNNER_KEYS - {"state", "pid"}}, "beat_age_s": beat_age_s})

    def test_a_fresh_beat_from_a_live_pid_is_live_and_gives_its_pid_numbers_and_holds(self):
        write_runner(self.path)
        self.assertEqual(self.read(), {"state": "live", "pid": 111, "beat_age_s": 5, "budget": 6, "used": 1.5,
                                       "load": 2.0, "load_max": 36, "swap": 0.1, "swap_max": 0.9,
                                       "load_hold": False, "swap_hold": False})

    def test_teamslot_live_runner_keeps_valid_teams(self):
        write_runner(self.path, teams={"moot": {"running": 8, "waiting": 3},
                                       "-": {"running": 0, "waiting": 1}})
        self.assertEqual(self.read().get("teams"), {"moot": {"running": 8, "waiting": 3},
                                                    "-": {"running": 0, "waiting": 1}})

    def test_teamslot_stale_runner_discards_teams(self):
        write_runner(self.path, beat=NOW - 61, teams={"moot": {"running": 8, "waiting": 3}})
        got = self.read()
        self.assertEqual(got["state"], "stale")
        self.assertNotIn("teams", got)

    def test_a_beat_of_exactly_60_seconds_is_live_and_an_older_beat_is_stale(self):
        write_runner(self.path, beat=NOW - 60)
        self.assertEqual(self.read()["state"], "live")
        write_runner(self.path, beat=NOW - 61)
        self.assertEqual(self.read()["state"], "stale")

    def test_codeteam_buildq_stale_sets_the_age_a_beat_may_reach(self):
        write_runner(self.path, beat=NOW - 15)
        self.assertEqual(self.read()["state"], "live")
        with patch.dict(os.environ, {"CODETEAM_BUILDQ_STALE": "10"}):
            self.assertEqual(self.read()["state"], "stale")

    def test_a_pid_not_in_alive_pids_is_stale_even_with_a_fresh_beat(self):
        write_runner(self.path)
        self.assert_gives_no_numbers(self.read(alive={222}), beat_age_s=5)
        self.assertEqual(self.read(alive={222})["state"], "stale")

    def test_alive_pids_none_skips_the_pid_test(self):
        write_runner(self.path, pid=4242)
        self.assertEqual(self.read(alive=None)["state"], "live")

    def test_a_stale_beat_gives_no_numbers_or_holds_but_the_beat_age(self):
        write_runner(self.path, beat=NOW - 61)
        got = self.read()
        self.assertEqual(got["state"], "stale")
        self.assert_gives_no_numbers(got, beat_age_s=61)

    def test_no_runner_file_is_none_with_nothing_else(self):
        self.assertEqual(self.read(), {**{k: None for k in RUNNER_KEYS}, "state": "none"})

    def test_an_empty_half_written_list_or_string_beat_runner_file_is_question_mark(self):
        for text in ("", '{"pid": 111, "beat": ', "[1, 2]", json.dumps({**RUNNER_FIELDS, "beat": "soon"})):
            self.path.write_text(text)
            got = self.read()
            self.assertEqual(got["state"], "?", text)
            self.assert_gives_no_numbers(got, beat_age_s=None)

    def test_a_runner_file_that_cannot_be_read_is_question_mark(self):
        self.path.mkdir()
        self.assertEqual(self.read()["state"], "?")

    def test_a_beat_that_is_nan_or_infinite_is_question_mark(self):
        for beat in (float("nan"), float("inf")):
            write_runner(self.path, beat=beat)
            self.assertEqual(self.read()["state"], "?", beat)

    def test_nan_and_infinite_numbers_read_as_none_and_the_rest_is_kept(self):
        write_runner(self.path, budget=float("nan"), used=float("inf"), swap=float("-inf"))
        got = self.read()
        self.assertEqual((got["state"], got["budget"], got["used"], got["swap"]), ("live", None, None, None))
        self.assertEqual((got["load"], got["load_max"], got["swap_max"]), (2.0, 36, 0.9))

    def test_a_hold_that_is_not_a_bool_reads_as_none_and_a_bool_is_kept(self):
        write_runner(self.path, load_hold="yes", swap_hold=1)
        got = self.read()
        self.assertEqual((got["load_hold"], got["swap_hold"]), (None, None))
        write_runner(self.path, load_hold=True, swap_hold=False)
        got = self.read()
        self.assertIs(got["load_hold"], True)
        self.assertIs(got["swap_hold"], False)

    def test_reading_the_runner_changes_no_byte_mtime_or_entry_under_run_and_creates_no_lock(self):
        write_runner(self.path)
        queue = self.run / "queue"
        queue.mkdir()
        (queue / ".runner.lock").write_text("")
        os.utime(self.path, (NOW - 900, NOW - 900))
        before = self.run_listing()
        self.read()
        self.read(alive=None)
        self.assertEqual(self.run_listing(), before)

    def run_listing(self):
        """Every path under run/ with its kind, bytes and mtime."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}


class QueueCollectTests(unittest.TestCase):
    """collect() over a fixture run/ folder: the snapshot's builds["queue"], the job fields that never reach the
    snapshot, CODETEAM_QUEUE_DIR, and the deck writing nothing under run/."""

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
                              queue_dir=self.queue, metrics_dir=self.metrics, projects_dir=self.projects, cache=cache, state_dir=self.root / "empty-state")

    def record_run(self):
        """Every path under run/ with its kind, bytes and mtime: a write, a new file or a moved mtime shows here."""
        return {p: (p.is_dir(), p.read_bytes() if p.is_file() else None, p.stat().st_mtime_ns)
                for p in [self.run, *sorted(self.run.rglob("*"))]}

    def test_collect_gives_the_queue_the_contract_shape(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=111, cost=2.5, team="tessa"))
        queue = self.snapshot()["builds"]["queue"]
        self.assertEqual(set(queue), {"state", "unknown", "runner", "classes"})
        self.assertEqual((queue["state"], queue["unknown"]), ("ok", 0))
        self.assertEqual(set(queue["runner"]), RUNNER_KEYS)
        self.assertEqual([c["class"] for c in queue["classes"]], ["full", "post", "pre", "dev"])
        for c in queue["classes"]:
            with self.subTest(cls=c["class"]):
                self.assertEqual(set(c), {"class", "guaranteed", "ceiling", "held", "running", "queued", "waits",
                                          "broken"})
                self.assertEqual(set(c["waits"]), {"n", "median_s", "max_s", "window_h"})
        running = queue_class(queue, "full")["running"][0]
        self.assertTrue({"running_s", "pid_alive", "ticket", "team", "cost"} <= set(running), running)

    def test_no_job_env_or_command_reaches_the_snapshot(self):
        put_job(self.queue, "r1", job("r1", state="running", started=NOW - 60, pid=111,
                                      env={"ZONE_TOKEN": "env-marker-4417"},
                                      command="make zone-test-one DIR=cmd-marker-9021"))
        snap = self.snapshot()
        self.assertEqual(tickets(queue_class(snap["builds"]["queue"], "full")["running"]), ["r1"])
        text = json.dumps(snap)
        self.assertNotIn("env-marker-4417", text)
        self.assertNotIn("cmd-marker-9021", text)

    def test_builds_carries_the_queue_dict_and_no_slots_key(self):
        builds = self.snapshot()["builds"]
        self.assertNotIn("slots", builds)
        self.assertIsInstance(builds["queue"], dict)

    def test_collect_reads_the_codeteam_queue_dir_when_no_queue_dir_is_given(self):
        put_job(self.queue, "env-job", job("env-job", state="running", started=NOW - 60, pid=111))
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(self.queue)}):
            snap = self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text="",
                                  metrics_dir=self.metrics, projects_dir=self.projects, state_dir=self.root / "empty-state")
        self.assertEqual(tickets(queue_class(snap["builds"]["queue"], "full")["running"]), ["env-job"])

    def test_an_empty_codeteam_queue_dir_means_unset_and_the_run_queue_is_read(self):
        put_job(self.queue, "run-job", job("run-job", state="running", started=NOW - 60, pid=111))
        with patch("codeteam2.deck.collect.CT_HOME", self.root), patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": ""}):
            snap = self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                                  metrics_dir=self.metrics, projects_dir=self.projects, state_dir=self.root / "empty-state")
        self.assertEqual(tickets(queue_class(snap["builds"]["queue"], "full")["running"]), ["run-job"])

    def test_codeteam_queue_conf_points_the_config_elsewhere(self):
        elsewhere = self.root / "elsewhere.toml"
        elsewhere.write_text("[classes.full]\nguaranteed = 1\nceiling = 5\n")
        with patch.dict(os.environ, {"CODETEAM_QUEUE_CONF": str(elsewhere)}):
            queue = self.snapshot()["builds"]["queue"]
        self.assertEqual(queue_class(queue, "full")["ceiling"], 5)

    def test_an_explicit_queue_conf_beats_codeteam_queue_conf(self):
        explicit = self.root / "explicit.toml"
        explicit.write_text("[classes.full]\nceiling = 3\n")
        env_conf = self.root / "env.toml"
        env_conf.write_text("[classes.full]\nceiling = 5\n")
        with patch.dict(os.environ, {"CODETEAM_QUEUE_CONF": str(env_conf)}):
            snap = self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                                  queue_dir=self.queue, queue_conf=explicit, metrics_dir=self.metrics,
                                  projects_dir=self.projects, state_dir=self.root / "empty-state")
        self.assertEqual(queue_class(snap["builds"]["queue"], "full")["ceiling"], 3)

    def test_an_empty_codeteam_queue_conf_means_unset_and_the_queue_toml_beside_the_queue_is_read(self):
        (self.run / "queue.toml").write_text("[classes.full]\nguaranteed = 1\nceiling = 4\n")
        with patch.dict(os.environ, {"CODETEAM_QUEUE_CONF": ""}):
            queue = self.snapshot()["builds"]["queue"]
        self.assertEqual(queue_class(queue, "full")["ceiling"], 4)

    def test_collect_runs_no_sysctl(self):
        calls = []

        def refuse(argv, *args, **kwargs):
            calls.append(argv)
            raise FileNotFoundError(2, "not run in a test", argv[0])

        with patch("codeteam2.deck.collect.subprocess.run", side_effect=refuse):
            self.c.collect(teams_dir=self.teams, now=NOW, herdr=self.herdr, ps_text=PS_RUNNER,
                           queue_dir=self.queue, metrics_dir=self.metrics, projects_dir=self.projects, state_dir=self.root / "empty-state")
        self.assertEqual([argv for argv in calls if "sysctl" in str(argv)], [])

    def test_an_explicit_queue_dir_beats_codeteam_queue_dir(self):
        other = self.root / "other" / "queue"
        put_job(other, "other-job", job("other-job", state="running", started=NOW - 60, pid=111))
        put_job(self.queue, "mine", job("mine", state="running", started=NOW - 60, pid=111))
        with patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(other)}):
            snap = self.snapshot()
        self.assertEqual(tickets(queue_class(snap["builds"]["queue"], "full")["running"]), ["mine"])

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

    def test_snapshot_is_json_and_lists_the_codeteam2_team_with_its_sessions(self):
        json.dumps(self.snap)
        tessa = self._team("tessa")
        self.assertEqual(tessa["state"], "up")
        self.assertEqual(sorted(s["name"] for s in tessa["sessions"]), ["Coord-a", "Orc-Tessa"])

    def test_session_rows_carry_their_flags_and_the_alerts_carry_their_kinds(self):
        tessa = self._team("tessa")
        orc = self._session(tessa, "Orc-Tessa")
        lane = self._session(tessa, "Coord-a")
        self.assertEqual(orc["transcript_state"], "ended")
        self.assertTrue(orc["flags"]["between_turns"])
        self.assertEqual(orc["context"]["used_pct"], 42.0)
        self.assertTrue(lane["flags"]["blocked"])
        self.assertEqual(lane["flags"]["blocked_for_s"], 300)
        self.assertTrue(lane["flags"]["held"])
        kinds = {a["kind"] for a in self.snap["alerts"]}
        self.assertTrue({"blocked", "held"} <= kinds, kinds)
        self.assertNotIn("heartbeat", kinds)

    def test_a_team_whose_v2_folder_does_not_exist_is_v1_and_gets_none_created(self):
        bramble = self._team("bramble")
        self.assertEqual(bramble["state"], "v1")
        self.assertEqual(bramble["sessions"], [])
        self.assertFalse((self.bramble_home / "v2").exists())


BOUNDARY = {"type": "system", "subtype": "compact_boundary"}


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

    def test_a_worktree_is_a_folder_with_a_git_file_or_folder_and_the_walk_does_not_go_inside_one(self):
        root = self.root / "team"
        got = self.c.parse_du(du_output(root, disk_tree(root)), root)
        self.assertEqual([w["path"] for w in got["worktrees"]],
                         [f"{root}/wt-a", f"{root}/wt-a2", f"{root}/wt-b", f"{root}/wt-c", f"{root}/wt-d"])

    def test_only_the_five_largest_worktrees_are_kept_largest_first(self):
        root = self.root / "team"
        got = self.c.parse_du(du_output(root, disk_tree(root)), root)
        self.assertEqual([w["size_gb"] for w in got["worktrees"]], [6.0, 5.5, 5.0, 4.0, 3.0])
        self.assertEqual(got["size_gb"], 40.0)

    def test_part_sizes_are_kept_for_the_build_and_cache_folders_only(self):
        root = self.root / "team"
        got = {w["path"]: w["parts"] for w in self.c.parse_du(du_output(root, disk_tree(root)), root)["worktrees"]}
        self.assertEqual(got[f"{root}/wt-b"], {"cargo-target": 0.75, "target": 2.0, ".build": 1.0,
                                               "node_modules": 1.0, ".codegraph": 0.5, "scratchpad": 0.25})
        self.assertEqual(got[f"{root}/wt-a"], {"cargo-target": 4.0})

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
    """The readers that follow a growing file, over one Cache shared by every read of a test."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        self.cache = collect.Cache()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_count_compactions_counts_only_the_boundaries_appended_since_the_last_read(self):
        path = self.root / "t.jsonl"
        write_jsonl(path, [BOUNDARY, USER_TURN, BOUNDARY])
        self.assertEqual(self.c.count_compactions(path, self.cache), (2, False))
        append_text(path, "".join(json.dumps(r) + "\n" for r in [USER_TURN, BOUNDARY, BOUNDARY]))
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 4)
        append_text(path, json.dumps(USER_TURN) + "\n")
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 4)

    def test_count_compactions_holds_back_an_unfinished_last_line_until_it_is_completed(self):
        path = self.root / "t.jsonl"
        write_jsonl(path, [BOUNDARY])
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 1)
        append_text(path, json.dumps(BOUNDARY)[:-1])
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 1)
        append_text(path, "}\n")
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 2)

    def test_count_compactions_reads_a_shrunk_file_from_the_start_again(self):
        path = self.root / "t.jsonl"
        write_jsonl(path, [BOUNDARY, USER_TURN, BOUNDARY, USER_TURN, BOUNDARY])
        self.assertEqual(self.c.count_compactions(path, self.cache)[0], 3)
        write_jsonl(path, [BOUNDARY])
        self.assertEqual(self.c.count_compactions(path, self.cache), (1, False))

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
                                  metrics_dir=root / "metrics", projects_dir=root / "projects", state_dir=root / "empty-state")
        git_calls = [c for c in calls if c and os.path.basename(c[0]) == "git"]
        self.assertEqual(git_calls, [], calls)
        tessa = snap["teams"][0]
        self.assertNotIn("error", tessa, tessa)
        lane_row = next((s for s in tessa["sessions"] if s["name"] == "Coord-a"), None)
        self.assertIsNotNone(lane_row, tessa)
        # v1's lane_wt: <repo name>-<short target>-<lane>, the repo name from origin (repo_name_of), target exchange.
        repo_name, short_target = "moot-ee-bench", "exchange"
        self.assertEqual(lane_row["cwd"], str(team_root / "workcrews" / "a" / f"{repo_name}-{short_target}-a"))


class BuildToolsTests(unittest.TestCase):
    """A process is a build in a worktree only when it names the worktree and runs a build tool."""

    def setUp(self):
        from codeteam2.deck import collect
        self.c = collect
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_build_procs_leaves_out_tail_and_less_that_only_name_the_worktree(self):
        ps = self.c.read_ps(
            "  PID ELAPSED ARGS\n"
            " 3001 13:00 tail -f /a/wt/log\n"
            " 3002 13:00 less /a/wt/x\n"
            " 3003 02:00 cargo build --manifest-path /a/wt/Cargo.toml\n"
            " 3004 02:00 make -C /a/wt\n")
        self.assertEqual(sorted(p["pid"] for p in self.c.build_procs(ps, "/a/wt")), [3003, 3004])

    def test_a_silent_agent_named_only_by_a_tail_or_less_process_is_stalled(self):
        wt = self.root / "wt-a"
        ps_text = f"  PID ELAPSED ARGS\n 3001 13:00 tail -f {wt}/log\n 3002 13:00 less {wt}/x\n"
        snap = silent_lane_snapshot(self.c, self.root, wt, ps_text)
        self.assertTrue(lane_agent(snap)["flags"]["stalled"])


class PsFailureTests(unittest.TestCase):
    """When ps did not answer, a silent agent is not stalled (no process list says it has no build), and the
    snapshot's errors name ps."""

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

    def test_when_ps_fails_the_silent_agent_is_not_stalled_and_errors_name_ps(self):
        wt = self.root / "wt-a"
        with patch("codeteam2.deck.collect.subprocess.run", side_effect=FileNotFoundError(2, "no ps", "ps")):
            snap = silent_lane_snapshot(self.c, self.root, wt, ps_text=None)
        self.assertFalse(lane_agent(snap)["flags"]["stalled"])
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
                   json.dumps(BOUNDARY) + "\n", json.dumps({"type": "user", "message": {"content": "a b"}},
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
        self.dirs, _, self.launch = orc_team(self.root, "alpha-launch")
        self.elsewhere = self.root / "elsewhere"
        self.metrics = self.dirs["metrics_dir"]

    def transcript(self, last_cwd):
        """The orchestrator's transcript: its first record written in the launch folder, its last in last_cwd
        (no cwd at all when last_cwd is None)."""
        last = {"type": "assistant", "timestamp": iso(NOW - 100),
                "message": {"content": [{"type": "text", "text": "ok"}]}}
        if last_cwd is not None:
            last["cwd"] = str(last_cwd)
        first = {"type": "user", "timestamp": iso(NOW - 200), "message": {"content": "[codeteam] hi"}}
        if last_cwd is not None:
            first["cwd"] = str(self.launch)
        write_jsonl(self.dirs["projects_dir"] / "-tessa" / "sid-orc.jsonl", [first, last])

    def orc(self):
        team = orc_team_snapshot(self.c, self.dirs)["teams"][0]
        return next(s for s in team["sessions"] if s["key"] == "orc")

    def cells(self, row):
        return (row.get("context") or {}).get("used_pct"), (row.get("cost") or {}).get("session_usd")

    def test_a_record_only_in_the_log_of_the_transcripts_cwd_gives_the_context_and_cost(self):
        write_jsonl(self.metrics / "alpha-launch.jsonl", [status_row("sid-other", NOW - 60, 77, 7.0, self.launch)])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere)])
        self.transcript(self.elsewhere)
        self.assertEqual(self.cells(self.orc()), (19, 19.31))

    def test_a_newer_record_in_the_transcripts_cwd_log_wins_over_an_older_one_in_the_launch_log(self):
        write_jsonl(self.metrics / "alpha-launch.jsonl", [status_row("sid-orc", NOW - 600, 30, 5.0, self.launch)])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere)])
        self.transcript(self.elsewhere)
        self.assertEqual(self.cells(self.orc()), (19, 19.31))

    def test_a_transcript_without_a_cwd_takes_the_launch_logs_record_as_before(self):
        # Passes on the old code too: it guards today's behaviour, which the change must keep.
        write_jsonl(self.metrics / "alpha-launch.jsonl", [status_row("sid-orc", NOW - 600, 30, 5.0, self.launch)])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere)])
        self.transcript(None)
        self.assertEqual(self.cells(self.orc()), (30, 5.0))

    def seat(self, row):
        return (row.get("cost") or {}).get("seat_today_usd")

    def test_a_win_in_the_transcripts_cwd_log_counts_seat_cost_under_that_cwd(self):
        # No .git anywhere: the cwd is its own root. 19.31 + 2.0 are under elsewhere; 100.0 is under the launch
        # folder and would be the sum if the launch root were used.
        write_jsonl(self.metrics / "elsewhere.jsonl", [
            status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere),
            status_row("sid-x", NOW - 120, 5, 2.0, self.elsewhere / "sub"),
            status_row("sid-y", NOW - 120, 5, 100.0, self.launch)])
        self.transcript(self.elsewhere)
        row = self.orc()
        self.assertEqual(self.cells(row), (19, 19.31))
        self.assertAlmostEqual(self.seat(row), 21.31)

    def test_a_win_in_the_log_of_a_cwd_inside_a_worktree_counts_seat_cost_under_that_worktrees_root(self):
        # The transcript's cwd is elsewhere/sub inside the worktree elsewhere: the record is in sub.jsonl and seat
        # cost covers elsewhere (19.31 + 2.0), not only elsewhere/sub (19.31), nor the launch folder's 100.0.
        (self.elsewhere / "sub").mkdir(parents=True)
        (self.elsewhere / ".git").mkdir()
        write_jsonl(self.metrics / "sub.jsonl", [
            status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere / "sub"),
            status_row("sid-x", NOW - 120, 5, 2.0, self.elsewhere / "other"),
            status_row("sid-y", NOW - 120, 5, 100.0, self.launch)])
        self.transcript(self.elsewhere / "sub")
        row = self.orc()
        self.assertEqual(self.cells(row), (19, 19.31))
        self.assertAlmostEqual(self.seat(row), 21.31)

    def test_a_win_in_the_launch_log_counts_seat_cost_under_the_launch_folder(self):
        # The launch log's record is newer, so it wins; 30.0 + 4.0 are under the launch folder, and 50.0 (under
        # elsewhere) would be counted if the transcript cwd's root were used.
        write_jsonl(self.metrics / "alpha-launch.jsonl", [
            status_row("sid-orc", NOW - 60, 30, 30.0, self.launch),
            status_row("sid-p", NOW - 120, 5, 4.0, self.launch / "sub"),
            status_row("sid-q", NOW - 120, 5, 50.0, self.elsewhere)])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 600, 19, 19.31, self.elsewhere)])
        self.transcript(self.elsewhere)
        row = self.orc()
        self.assertEqual(self.cells(row), (30, 30.0))
        self.assertAlmostEqual(self.seat(row), 34.0)

    def test_a_timestamp_tie_takes_the_launch_logs_record(self):
        write_jsonl(self.metrics / "alpha-launch.jsonl", [status_row("sid-orc", NOW - 60, 30, 5.0, self.launch)])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 60, 19, 19.31, self.elsewhere)])
        self.transcript(self.elsewhere)
        self.assertEqual(self.cells(self.orc()), (30, 5.0))

    def test_an_undated_record_in_the_launch_log_loses_to_a_dated_one_in_the_transcripts_cwd_log(self):
        undated = status_row("sid-orc", NOW - 60, 30, 5.0, self.launch)
        del undated["ts"]
        write_jsonl(self.metrics / "alpha-launch.jsonl", [undated])
        write_jsonl(self.metrics / "elsewhere.jsonl", [status_row("sid-orc", NOW - 600, 19, 19.31, self.elsewhere)])
        self.transcript(self.elsewhere)
        self.assertEqual(self.cells(self.orc()), (19, 19.31))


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

    def test_the_team_row_counts_the_broadcasts_apart_and_mail_waiting_stays_the_total(self):
        team = orc_team_snapshot(self.c, self.dirs)["teams"][0]
        self.assertEqual(team["mail_waiting"], 7)
        self.assertEqual(team["messages"]["held"], 1)
        self.assertEqual(team.get("broadcasts_waiting"), 5)

    def test_a_sessions_mail_cell_gives_its_broadcasts_and_the_age_of_its_oldest_mail(self):
        sessions = {s["key"]: s for s in orc_team_snapshot(self.c, self.dirs)["teams"][0]["sessions"]}
        orc, lane = sessions["orc"]["mail"], sessions["a"]["mail"]
        self.assertEqual((orc["waiting"], orc["held"], orc["oldest_waiting_s"]), (3, 0, 90 * MIN))
        self.assertEqual((lane["waiting"], lane["held"]), (1, 1))
        self.assertEqual(orc.get("broadcasts"), 1)
        self.assertEqual(orc.get("oldest_mail_s"), 30 * MIN)
        self.assertEqual(lane.get("broadcasts"), 1)
        self.assertIsNone(lane.get("oldest_mail_s"))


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

    def manifests(self, teams_dir=None):
        return [str(p.relative_to(self.root)) for p in
                self.c.team_manifests(teams_dir, home=self.home, devlop=self.devlop)]

    def test_a_team_keeping_its_own_manifest_is_shown_and_production_wins_a_name(self):
        self.assertEqual(self.manifests(), ["codeteam/teams/codeteam.toml",
                                            "devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml",
                                            "codeteam/teams/moot.toml"])

    def test_a_fixture_folder_is_all_a_test_sees(self):
        self.assertEqual(self.manifests(self.home / "teams"), ["codeteam/teams/codeteam.toml", "codeteam/teams/moot.toml"])


if __name__ == "__main__":
    unittest.main()
