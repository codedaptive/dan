"""Tests for the deck (codeteam2 deck): the collectors over fixture files, the flags and alerts, the screen drawn
from a fixture snapshot, the `deck` subcommand and its --pane, and collect() over a fixture team folder.

Every path is a tempdir fixture, herdr is a fake and ps is text: no live team, no herdr, no git, no network.
The deck modules are imported inside each class's setUp, so a class whose module is missing fails on its own.
"""
import contextlib
import copy
import datetime as dt
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.herdr import Herdr, HerdrError  # noqa: E402

# 15:00 local on 2026-11-02. "Today" in the messages fixture starts at local midnight.
NOW = dt.datetime(2026, 11, 2, 15, 0).astimezone().timestamp()
MIN = 60
HOUR = 3600
SPARK_CHARS = " ▁▂▃▄▅▆▇█"


def iso(ts):
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def epoch(text):
    return dt.datetime.fromisoformat(text).timestamp()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def seed_messages(store):
    """Mail around NOW, in creation order (= id order = time order): one from yesterday, a held and a queued
    message, two delivered today (one a broadcast to ALL, one with a long body), and a runtime command that
    no count may include."""
    from codeteam2.store import RUNTIME

    def put(ts, sender, recipient, target, state="delivered", delivered=None, body="a note"):
        mid = store.add("general", sender, "REQUEST", recipient, target, body)
        store.db.execute("UPDATE messages SET ts=?, state=?, delivered_at=? WHERE id=?",
                         (iso(ts), state, iso(delivered) if delivered else None, mid))
        return mid

    ids = {
        "old": put(NOW - 29 * HOUR, "Old", "Coord-a", "a", delivered=NOW - 29 * HOUR),
        "held": put(NOW - 150 * MIN, "Orc", "Coord-b", "b", state="held"),
        "queued": put(NOW - 110 * MIN, "Orc", "Coord-a", "a", state="queued"),
        "direct": put(NOW - 45 * MIN, "Coord-a", "Orc", "orc", delivered=NOW - 44 * MIN,
                      body="line one\n\n   line   two " + "x" * 200),
        "broadcast": put(NOW - 30 * MIN, "Kong", "ALL", "orc", delivered=NOW - 29 * MIN),
    }
    ids["runtime"] = store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/compact")
    store.db.execute("UPDATE messages SET ts=?, state='queued' WHERE id=?", (iso(NOW - 5 * MIN), ids["runtime"]))
    return ids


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
        self.assertEqual(Path(self.c.git_dir(wt)), real)

    def test_git_dir_is_none_without_git(self):
        self.assertIsNone(self.c.git_dir(self.root / "plain"))

    def _holder_file(self, name="slot0", pid=4242, since=NOW - 90):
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

    def test_read_slots_gives_four_slots_and_the_live_queue_oldest_first(self):
        slots = self.root / "slots"
        (slots / "queue").mkdir(parents=True)
        holder = {"pid": 111, "team": "tessa", "session": "Coord-a", "worktree": "/t/wt", "tool": "cargo",
                  "since": int(NOW - 30)}
        (slots / "slot0").write_text(json.dumps(holder))
        (slots / "slot1").write_text(json.dumps({**holder, "pid": 222}))     # pid 222 is dead
        (slots / "slot2").write_text("")
        (slots / "slot3").write_text("111 cargo build\n")                    # old format
        (slots / "queue" / f"{int((NOW - 120) * 1e9)}-555").touch()
        (slots / "queue" / f"{int((NOW - 10) * 1e9)}-666").touch()
        (slots / "queue" / f"{int((NOW - 500) * 1e9)}-777").touch()         # pid 777 is dead
        got = self.c.read_slots(slots, {111, 555, 666}, NOW)
        self.assertEqual([s["slot"] for s in got["slots"]], [0, 1, 2, 3])
        self.assertEqual([s["state"] for s in got["slots"]], ["held", "free", "?", "?"])
        self.assertEqual(got["slots"][0]["for_s"], 30)
        self.assertEqual([q["pid"] for q in got["queue"]], [555, 666])
        self.assertEqual([round(q["waiting_s"]) for q in got["queue"]], [120, 10])

    def test_a_missing_slots_dir_shows_question_marks(self):
        got = self.c.read_slots(self.root / "nope", set(), NOW)
        self.assertEqual([s["state"] for s in got["slots"]], ["?"] * 4)
        self.assertEqual(got["queue"], [])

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


class ModelTests(unittest.TestCase):
    """model.py: pure functions over plain dicts. Each flag has a fixture that raises it and one that does not."""

    def setUp(self):
        from codeteam2.deck import model
        self.m = model
        self.th = dict(model.THRESHOLDS)

    def _sess(self, status="working", since=NOW - 600, transcript="in-turn", held=0, key="a", **extra):
        sess = {"team": "tessa", "key": key, "name": f"Coord-{key}", "role": "lane", "agent": f"tessa-{key}",
                "cwd": "/t/wt-s", "sid": f"sid-{key}", "herdr": {"status": status, "since": since},
                "transcript_state": transcript, "transcript_mtime": NOW - 60,
                "mail": {"waiting": held, "held": held, "delivered_today": 0, "oldest_waiting_s": None},
                "agents": [], "draft_since": None, "api_error": None, "recent": {"tools": [], "messages": []}}
        sess.update(extra)
        return sess

    def _agent(self, agent_id="a1", finished=False, last_write=NOW - 60, parent=None, last_state="in-turn"):
        return {"id": agent_id, "type": "coder", "description": "", "depth": 2, "parent": parent,
                "finished": finished, "worktree": "/t/wt-a", "started": NOW - HOUR, "last_write": last_write,
                "last_state": last_state, "tokens": None}

    def _team(self, sessions=(), state="up", heartbeat_age_s=5, cap=None, lanes_running=0, disk=None):
        return {"name": "tessa", "state": state, "heartbeat_age_s": heartbeat_age_s, "cap": cap,
                "running": len(sessions), "lanes_running": lanes_running, "mail_waiting": 0, "msgs_last_hour": 0,
                "free_gb": None, "messages": None, "disk": disk, "sessions": list(sessions)}

    def _snap(self, teams=(), free_gb=200.0):
        return {"version": 1, "at": NOW, "teams": list(teams), "volume": {"free_gb": free_gb},
                "builds": {"slots": [], "queue": [], "warms": [], "largest": [], "procs": {}},
                "disk_at": None, "alerts": []}

    def _kinds(self, snap, th=None):
        th = th or self.th
        self.m.derive(snap, NOW, th)
        return {a["kind"] for a in self.m.alerts(snap, NOW, th)}

    def test_between_turns_when_working_and_the_turn_has_ended(self):
        flags = self.m.session_flags(self._sess("working", transcript="ended"), NOW, self.th)
        self.assertTrue(flags["between_turns"])

    def test_not_between_turns_while_the_turn_runs_or_the_session_is_idle_or_unknown(self):
        for status, transcript in (("working", "in-turn"), ("idle", "ended"), ("working", "?")):
            with self.subTest(status=status, transcript=transcript):
                flags = self.m.session_flags(self._sess(status, transcript=transcript), NOW, self.th)
                self.assertFalse(flags["between_turns"])

    def test_blocked_session_raises_blocked_with_how_long(self):
        flags = self.m.session_flags(self._sess("blocked", since=NOW - 150), NOW, self.th)
        self.assertTrue(flags["blocked"])
        self.assertEqual(flags["blocked_for_s"], 150)

    def test_working_session_is_not_blocked(self):
        flags = self.m.session_flags(self._sess("working"), NOW, self.th)
        self.assertFalse(flags["blocked"])
        self.assertIsNone(flags["blocked_for_s"])

    def test_held_mail_flags_the_session(self):
        self.assertTrue(self.m.session_flags(self._sess(held=2), NOW, self.th)["held"])

    def test_no_held_mail_does_not_flag_the_session(self):
        self.assertFalse(self.m.session_flags(self._sess(held=0), NOW, self.th)["held"])

    def test_agent_with_no_write_for_13_minutes_and_no_build_is_stalled(self):
        agent = self._agent(last_write=NOW - 13 * MIN)
        flags = self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)
        self.assertTrue(flags["stalled"])

    def test_a_build_in_the_agent_worktree_is_not_a_stall(self):
        agent = self._agent(last_write=NOW - 13 * MIN)
        flags = self.m.agent_flags(agent, [agent], self._sess(), {"/t/wt-a": [4242]}, NOW, self.th)
        self.assertFalse(flags["stalled"])

    def test_a_recent_write_is_not_a_stall(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)["stalled"])

    def test_a_finished_agent_is_not_stalled(self):
        agent = self._agent(finished=True, last_write=NOW - 13 * MIN)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)["stalled"])

    def test_subagent_waits_on_a_finished_child_when_its_turn_ended_before_the_child_finished(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="ended")
        child = self._agent("c1", finished=True, last_write=NOW - 100, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertTrue(flags["waiting_on_finished_child"])

    def test_parent_still_in_turn_is_not_waiting_on_its_child(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="in-turn")
        child = self._agent("c1", finished=True, last_write=NOW - 100, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertFalse(flags["waiting_on_finished_child"])

    def test_child_finished_before_the_parent_last_wrote_is_not_waiting(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="ended")
        child = self._agent("c1", finished=True, last_write=NOW - 700, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertFalse(flags["waiting_on_finished_child"])

    def test_session_waits_on_a_finished_child_when_its_turn_ended(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        ended = self._sess("working", transcript="ended", transcript_mtime=NOW - 600, agents=[child])
        self.assertIn("child_finished", self._kinds(self._snap([self._team([ended])])))

    def test_session_in_turn_with_a_finished_child_is_not_waiting(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        in_turn = self._sess("working", transcript="in-turn", transcript_mtime=NOW - 600, agents=[child])
        self.assertNotIn("child_finished", self._kinds(self._snap([self._team([in_turn])])))

    def test_agent_orphaned_when_its_session_has_exited_and_it_is_recent(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertTrue(self.m.agent_flags(agent, [agent], self._sess("absent"), {}, NOW, self.th)["orphan"])

    def test_agent_of_a_working_session_is_not_orphaned(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess("working"), {}, NOW, self.th)["orphan"])

    def test_blocked_alert_is_raised_past_two_minutes_only(self):
        self.assertIn("blocked", self._kinds(self._snap([self._team([self._sess("blocked", since=NOW - 150)])])))
        self.assertNotIn("blocked", self._kinds(self._snap([self._team([self._sess("blocked", since=NOW - 60)])])))

    def test_held_alert_is_raised_only_with_held_mail(self):
        self.assertIn("held", self._kinds(self._snap([self._team([self._sess(held=2)])])))
        self.assertNotIn("held", self._kinds(self._snap([self._team([self._sess(held=0)])])))

    def test_heartbeat_alert_is_raised_for_an_up_team_only(self):
        self.assertIn("heartbeat", self._kinds(self._snap([self._team(state="up", heartbeat_age_s=90)])))
        self.assertNotIn("heartbeat", self._kinds(self._snap([self._team(state="down", heartbeat_age_s=90)])))

    def test_stalled_alert_is_raised_for_a_silent_subagent(self):
        stalled = self._sess(agents=[self._agent(last_write=NOW - 13 * MIN)])
        quiet = self._sess(agents=[self._agent(last_write=NOW - 60)])
        self.assertIn("stalled", self._kinds(self._snap([self._team([stalled])])))
        self.assertNotIn("stalled", self._kinds(self._snap([self._team([quiet])])))

    def test_disk_low_alert_is_raised_under_50_gb_free(self):
        self.assertIn("disk_low", self._kinds(self._snap(free_gb=30.0)))
        self.assertNotIn("disk_low", self._kinds(self._snap(free_gb=120.0)))

    def test_over_cap_alert_is_raised_past_the_lane_cap(self):
        self.assertIn("over_cap", self._kinds(self._snap([self._team(cap=2, lanes_running=3)])))
        self.assertNotIn("over_cap", self._kinds(self._snap([self._team(cap=2, lanes_running=2)])))

    def test_build_output_alert_follows_the_threshold(self):
        def snap():
            disk = {"size_gb": 1.0, "worktrees": [{"path": "/t/wt-x", "size_gb": 1.0,
                                                   "parts": {"cargo-target": 1.0}}]}
            return self._snap([self._team(disk=disk)])
        self.assertNotIn("build_output", self._kinds(snap()))
        self.assertIn("build_output", self._kinds(snap(), dict(self.th, build_out_alert_gb=0.5)))

    def test_alert_log_keeps_one_line_per_key_with_its_first_seen_time(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        blocked = {"key": "blocked:tessa:Coord-b", "kind": "blocked", "team": "tessa", "session": "Coord-b",
                   "text": "Coord-b blocked", "since": NOW + 60}
        first = log.update([held], NOW)[0]
        second = log.update([held, blocked], NOW + 60)
        self.assertEqual([x["key"] for x in second], ["blocked:tessa:Coord-b", "held:tessa:Coord-a"])
        self.assertEqual(second[1], first)

    def test_alert_log_keeps_an_alert_after_its_condition_clears(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        blocked = {"key": "blocked:tessa:Coord-b", "kind": "blocked", "team": "tessa", "session": "Coord-b",
                   "text": "Coord-b blocked", "since": NOW + 60}
        log.update([held, blocked], NOW + 60)
        after = log.update([blocked], NOW + 120)
        self.assertEqual([x["key"] for x in after], ["blocked:tessa:Coord-b", "held:tessa:Coord-a"])

    def test_alert_log_has_one_line_when_a_key_repeats(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        self.assertEqual([x["key"] for x in log.update([held, dict(held)], NOW)], ["held:tessa:Coord-a"])


def render_session(team, key, name, role, status="working", since=NOW - 600, flags=None, held=0, agents=()):
    base = {"between_turns": False, "blocked": False, "blocked_for_s": None, "held": False, "typing": False,
            "api_error": False}
    return {"team": team, "key": key, "name": name, "role": role, "agent": f"{team}-{key}",
            "cwd": f"/t/{team}/{key}", "sid": f"sid-{key}", "model": "claude-opus", "effort": "high",
            "herdr": {"status": status, "since": since}, "transcript_state": "in-turn",
            "transcript_mtime": NOW - 30,
            "context": {"used_pct": 42.0, "window": 1000000, "compactions": 2, "compactions_partial": False},
            "cache": {"warm": True, "expires_in_s": 1200, "hit_ratio": 0.9},
            "cost": {"session_usd": 3.2, "seat_today_usd": 10.1, "seat_today_partial": False},
            "mail": {"waiting": held, "held": held, "delivered_today": 4,
                     "oldest_waiting_s": 300 if held else None},
            "draft_since": None, "api_error": None, "idle_exit_in_s": None,
            "recent": {"tools": [{"name": "Bash", "summary": "pytest -q"}], "messages": []},
            "agents": list(agents), "flags": {**base, **(flags or {})}}


def render_agent(agent_id="a1"):
    return {"id": agent_id, "type": "coder",
            "description": "port the parser to the new store API, then fix the three failing tests in the lane",
            "depth": 2, "parent": None, "finished": False, "worktree": "/t/alpha/wt", "started": NOW - 900,
            "last_write": NOW - 40, "last_state": "in-turn", "tokens": 12345,
            "flags": {"stalled": False, "waiting_on_finished_child": False, "orphan": False}}


def render_messages():
    return {"hourly": [i % 5 for i in range(24)], "last_hour": 7,
            "top_senders": [["Orc-Alpha", 5], ["Coord-a", 3]], "top_recipients": [["Coord-a", 4]],
            "broadcasts_today": 1, "queued": 2, "held": 2, "delivered_today": 9,
            "last": [{"id": 9, "ts": NOW - 60, "sender": "Orc-Alpha", "kind": "REQUEST", "recipient": "Coord-a",
                      "text": "check the dialog on the screen now"}],
            "by_target": {"a": {"waiting": 2, "held": 2, "delivered_today": 4, "oldest_waiting_ts": iso(NOW - 600)}},
            "max_id": 40}


def render_snapshot():
    """Two teams. alpha is up with a blocked session, a held one, a subagent, a build and a long alert. beta is
    down, and its messages, disk and free space are None (failed sources)."""
    alpha = {"name": "alpha", "manifest": "/m/alpha.toml", "home": "/t/alpha/team", "root": "/t/alpha",
             "state": "up", "heartbeat_age_s": 5, "cap": 2, "running": 3, "lanes_running": 1, "mail_waiting": 2,
             "msgs_last_hour": 7, "free_gb": 300.0, "messages": render_messages(),
             "disk": {"size_gb": 80.0,
                      "worktrees": [{"path": "/t/alpha/wt", "size_gb": 40.0, "parts": {"cargo-target": 12.0}}]},
             "sessions": [
                 render_session("alpha", "orc", "Orc-Alpha", "orc", flags={"between_turns": True}),
                 render_session("alpha", "a", "Coord-a", "lane", status="blocked", since=NOW - 180, held=2,
                                flags={"blocked": True, "blocked_for_s": 180, "held": True},
                                agents=[render_agent()]),
                 render_session("alpha", "b", "Coord-b", "lane", status="idle", since=NOW - 60)]}
    beta = {"name": "beta", "manifest": "/m/beta.toml", "home": "/t/beta/team", "root": "/t/beta", "state": "down",
            "heartbeat_age_s": None, "cap": None, "running": 0, "lanes_running": 0, "mail_waiting": None,
            "msgs_last_hour": None, "free_gb": None, "messages": None, "disk": None,
            "sessions": [render_session("beta", "kong", "Kong", "guard", status="?", since=None)]}
    builds = {"slots": [{"slot": 0, "state": "held", "team": "alpha", "session": "Coord-a",
                         "worktree": "/t/alpha/wt", "tool": "cargo", "since": NOW - 120, "for_s": 120},
                        {"slot": 1, "state": "free"}, {"slot": 2, "state": "free"}, {"slot": 3, "state": "free"}],
              "queue": [{"pid": 555, "since": NOW - 30, "waiting_s": 30}],
              "warms": [{"state": "held", "worktree": "/t/alpha/wt2", "elapsed_s": 100}],
              "largest": [{"path": "/t/alpha/wt", "part": "cargo-target", "size_gb": 12.0}], "procs": {}}
    alerts = [{"key": "blocked:alpha:Coord-a", "kind": "blocked", "team": "alpha", "session": "Coord-a",
               "text": "Coord-a blocked for 3 min: a dialog is waiting on its screen, answer it or tell Bob, now",
               "since": NOW - 180}]
    return {"version": 1, "at": NOW, "took_s": 0.1, "errors": [], "volume": {"free_gb": 300.0},
            "teams": [alpha, beta], "builds": builds, "disk_at": NOW - 600, "alerts": alerts}


class RenderTests(unittest.TestCase):
    """render.py: the screen drawn from a fixture snapshot, at 120 and 80 columns."""

    def setUp(self):
        from codeteam2.deck import render
        self.r = render
        self.snap = render_snapshot()

    def _text(self, rows):
        return ["".join(text for text, _ in row) for row in rows]

    def test_every_row_fits_120_and_80_columns(self):
        for width in (120, 80):
            for text in self._text(self.r.render(self.snap, width)):
                self.assertLessEqual(len(text), width, text)

    def test_80_columns_keeps_every_row_of_120(self):
        self.assertEqual(len(self.r.render(self.snap, 80)), len(self.r.render(self.snap, 120)))

    def test_every_session_name_shows_at_both_widths(self):
        for width in (120, 80):
            text = "\n".join(self._text(self.r.render(self.snap, width)))
            for name in ("Orc-Alpha", "Coord-a", "Coord-b", "Kong"):
                self.assertIn(name, text, width)

    def test_blocked_and_held_segments_are_red(self):
        red = [text for row in self.r.render(self.snap, 120) for text, colour in row if colour == "red"]
        self.assertTrue(any("blocked" in text for text in red), red)
        self.assertTrue(any("held" in text for text in red), red)

    def test_a_failed_source_shows_a_question_mark(self):
        healthy = copy.deepcopy(self.snap)
        healthy["teams"][1].update({"messages": render_messages(), "free_gb": 300.0, "heartbeat_age_s": 5,
                                    "mail_waiting": 0, "msgs_last_hour": 0, "cap": 2,
                                    "disk": {"size_gb": 1.0, "worktrees": []}})
        healthy["teams"][1]["sessions"][0]["herdr"]["status"] = "idle"
        broken = "\n".join(self._text(self.r.render(self.snap, 120)))
        fine = "\n".join(self._text(self.r.render(healthy, 120)))
        self.assertGreater(broken.count("?"), fine.count("?"))

    def test_a_panel_with_nothing_to_show_takes_no_rows(self):
        bare = copy.deepcopy(self.snap)
        for team in bare["teams"]:
            for session in team["sessions"]:
                session["agents"] = []
        self.assertLess(len(self.r.render(bare, 120, all_agents=True)),
                        len(self.r.render(self.snap, 120, all_agents=True)))

    def test_a_sparse_snapshot_renders_without_raising(self):
        sparse = {"teams": [{"name": "t", "sessions": [{"name": "Coord-a", "herdr": {}}]}]}
        for snap in (sparse, {"teams": []}):
            with self.subTest(snap=snap):
                self.assertIsInstance(self.r.render(snap, 80), list)

    def test_sparkline_has_one_character_per_count(self):
        for counts in ([], [0] * 24, [1, 5, 9], list(range(24))):
            with self.subTest(counts=counts):
                line = self.r.sparkline(counts)
                self.assertEqual(len(line), len(counts))
                self.assertTrue(set(line) <= set(SPARK_CHARS), line)


class FakeDeckHerdr(Herdr):
    """A herdr whose run() is faked: each call's args are recorded, and the answers come from in-memory workspaces
    and panes. With `fail` set, every call raises it."""

    def __init__(self, workspaces, panes, fail=None):
        super().__init__("codeteam")
        self.workspaces, self.panes, self.fail = workspaces, panes, fail
        self.calls = []

    def run(self, *args, timeout=None, raw=False):
        self.calls.append(args)
        if self.fail:
            raise self.fail
        verb = args[:2]
        if verb == ("workspace", "list"):
            return {"workspaces": self.workspaces}
        if verb == ("workspace", "create"):
            self.workspaces.append({"workspace_id": "w2", "label": "deck"})
            self.panes.append({"pane_id": "p2", "workspace_id": "w2", "label": None})
            return {"workspace": {"workspace_id": "w2"}, "tab": {"tab_id": "t2"}, "root_pane": {"pane_id": "p2"}}
        if verb == ("pane", "list"):
            ws = args[3] if len(args) > 3 else None
            return {"panes": [p for p in self.panes if ws in (None, p["workspace_id"])]}
        if verb == ("pane", "rename"):
            for p in self.panes:
                if p["pane_id"] == args[2]:
                    p["label"] = args[3]
            return {}
        if verb == ("pane", "run"):
            return {}
        raise AssertionError(f"the deck made an unexpected herdr call: {args}")

    def verbs(self):
        return {call[:2] for call in self.calls}


class AppTests(unittest.TestCase):
    """app.py and the hook-in in cli.main: --json, the route before a team is built, and --pane."""

    def run_main(self, *argv):
        from codeteam2.cli import main
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_json_prints_the_collected_snapshot_for_the_named_team(self):
        snap = {"version": 1, "at": NOW, "teams": []}
        with patch("codeteam2.deck.collect.collect", return_value=snap) as collect:
            code, out, _ = self.run_main("deck", "--json", "x")
        self.assertEqual(code, 0)
        collect.assert_called_once()
        self.assertEqual(tuple(collect.call_args.args[0]), ("x",))
        self.assertEqual(json.loads(out), snap)

    def test_deck_is_routed_before_any_team_is_built(self):
        snap = {"version": 1, "at": NOW, "teams": []}
        with patch("codeteam2.cli.Team") as team, patch("codeteam2.deck.collect.collect", return_value=snap):
            self.run_main("deck", "--json", "x")
        team.assert_not_called()

    def test_pane_creates_the_deck_workspace_and_runs_the_deck_in_its_pane(self):
        from codeteam2.team import CODETEAM2
        fake = FakeDeckHerdr([{"workspace_id": "w1", "label": "tessa"}],
                             [{"pane_id": "p1", "workspace_id": "w1", "label": "tessa-orc"}])
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, _, _ = self.run_main("deck", "--pane", "moot", "tessera")
        self.assertEqual(code, 0)
        self.assertEqual(fake.verbs(), {("workspace", "list"), ("workspace", "create"), ("pane", "list"),
                                        ("pane", "rename"), ("pane", "run")})
        self.assertIn(("pane", "rename", "p2", "deck"), fake.calls)
        self.assertIn(("pane", "run", "p2", f"{CODETEAM2} deck moot tessera"), fake.calls)

    def test_pane_reuses_a_running_deck_pane_and_runs_nothing(self):
        fake = FakeDeckHerdr([{"workspace_id": "w9", "label": "deck"}],
                             [{"pane_id": "p5", "workspace_id": "w9", "label": "deck"}])
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, out, _ = self.run_main("deck", "--pane")
        self.assertEqual(code, 0)
        self.assertIn("deck already running in pane p5", out)
        self.assertFalse({("pane", "run"), ("pane", "rename"), ("workspace", "create")} & fake.verbs())

    def test_a_herdr_error_prints_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=HerdrError("exit", "boom"))
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            code, out, err = self.run_main("deck", "--pane")
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertIn("boom", out + err)

    def run_pane_with(self, fake):
        """`deck --pane` with herdr replaced by fake. An error that escapes main is reported as a failed assertion."""
        with patch("codeteam2.deck.app.Herdr", return_value=fake):
            try:
                return self.run_main("deck", "--pane")
            except Exception as e:
                self.fail(f"--pane let {type(e).__name__} escape instead of printing it: {e}")

    def test_pane_prints_a_herdr_timeout_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=subprocess.TimeoutExpired(["herdr", "workspace", "list"], 10))
        code, out, err = self.run_pane_with(fake)
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertNotIn("Traceback", out + err)

    def test_pane_prints_a_missing_herdr_binary_and_returns_1(self):
        fake = FakeDeckHerdr([], [], fail=FileNotFoundError(2, "No such file or directory", "herdr"))
        code, out, err = self.run_pane_with(fake)
        self.assertEqual(code, 1)
        self.assertIn("herdr:", out + err)
        self.assertNotIn("Traceback", out + err)


class ReadOnlyHerdr:
    """The two herdr reads the deck makes (agent list, pane list), answered from a fixture."""

    def __init__(self, agents, panes):
        self.agents, self.panes = agents, panes

    def run(self, *args, timeout=None):
        if args[:2] == ("agent", "list"):
            return {"agents": self.agents}
        if args[:2] == ("pane", "list"):
            return {"panes": self.panes}
        raise AssertionError(f"the deck made an unexpected herdr call: {args}")


def write_manifest(path, product, worktree_root, repo):
    path.write_text(f'product = "{product}"\nrepo = {json.dumps(str(repo))}\nbase = "main"\n'
                    f'repo_name = "{product}"\nworktree_root = {json.dumps(str(worktree_root))}\n')


class IntegrationTests(unittest.TestCase):
    """collect() end to end over a fixture tree: tessa is a codeteam2 team, bramble is still on v1."""

    def setUp(self):
        from codeteam2.deck import collect
        from codeteam2.store import Store
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        teams_dir, projects, metrics, slots = root / "teams", root / "projects", root / "metrics", root / "slots"
        for d in (teams_dir, projects, metrics, slots):
            d.mkdir()
        repo = root / "repo-tessa"
        write_manifest(teams_dir / "tessa.toml", "tessa", root / "team-tessa", repo)
        write_manifest(teams_dir / "bramble.toml", "bramble", root / "team-bramble", root / "repo-bramble")

        home = root / "team-tessa" / "team"
        home.mkdir(parents=True)
        (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {"a": {"path": "."}}}))
        v2 = home / "v2"
        (v2 / "launch").mkdir(parents=True)
        (v2 / "up").touch()
        (v2 / "heartbeat").write_text(str(int(NOW - 5)))
        (v2 / "state.json").write_text(json.dumps({
            "orc": {"status": "working", "state_since": NOW - 600, "sid": "sid-orc"},
            "a": {"status": "blocked", "state_since": NOW - 300, "sid": "sid-a"}}))
        store = Store(v2 / "messages.db")
        mid = store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        store.mark(mid, "held", "agent_blocked")
        store.db.close()
        turns = projects / "-tessa"
        turns.mkdir()
        write_jsonl(turns / "sid-orc.jsonl", [
            {"type": "user", "timestamp": iso(NOW - 700), "message": {"content": "[codeteam] hi"}},
            {"type": "assistant", "timestamp": iso(NOW - 690), "message": {"content": [{"type": "text", "text": "ok"}]}},
            {"type": "system", "subtype": "turn_duration", "timestamp": iso(NOW - 689)}])
        write_jsonl(metrics / "repo-tessa.jsonl", [{
            "ts": iso(NOW - 60), "session_id": "sid-orc", "cwd": str(repo),
            "raw": {"session_id": "sid-orc", "context_window": {"used_percentage": 42.0,
                                                               "context_window_size": 1000000},
                    "cost": {"total_cost_usd": 3.2},
                    "prompt_cache": {"warm": True, "expires_at": NOW + 1200, "hit_ratio": 0.9},
                    "model": {"id": "claude-opus"}, "effort": {"level": "high"}}}])

        self.bramble_home = root / "team-bramble" / "team"
        self.bramble_home.mkdir(parents=True)
        (self.bramble_home / "team.json").write_text(json.dumps({"product": "bramble", "lanes": {}}))

        herdr = ReadOnlyHerdr(
            agents=[{"pane_id": "p-orc", "workspace_id": "w1", "name": "tessa-orc", "agent_status": "working"},
                    {"pane_id": "p-a", "workspace_id": "w1", "name": "tessa-a", "agent_status": "blocked"}],
            panes=[{"pane_id": "p-orc", "workspace_id": "w1", "label": "tessa-orc"},
                   {"pane_id": "p-a", "workspace_id": "w1", "label": "tessa-a"}])
        self.snap = collect.collect(teams_dir=teams_dir, now=NOW, herdr=herdr, ps_text="", slots_dir=slots,
                            metrics_dir=metrics, projects_dir=projects)

    def _team(self, name):
        return next(t for t in self.snap["teams"] if t["name"] == name)

    def _session(self, team, name):
        return next(s for s in team["sessions"] if s["name"] == name)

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


USER_TURN = {"type": "user", "message": {"content": "work"}}
BOUNDARY = {"type": "system", "subtype": "compact_boundary"}


def append_text(path, text):
    with open(path, "a") as f:
        f.write(text)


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


def silent_lane_fixture(root, wt):
    """Team tessa with one working lane (session sid-a). Its one running subagent works in wt and last wrote 13
    minutes before NOW. Returns the folders collect() reads."""
    folders = {name: root / name for name in ("teams", "projects", "metrics", "slots")}
    for folder in folders.values():
        folder.mkdir()
    write_manifest(folders["teams"] / "tessa.toml", "tessa", root / "team-tessa", root / "repo-tessa")
    home = root / "team-tessa" / "team"
    (home / "v2" / "launch").mkdir(parents=True)
    (home / "team.json").write_text(json.dumps({"product": "tessa", "lanes": {"a": {"path": "."}}}))
    (home / "v2" / "state.json").write_text(json.dumps(
        {"a": {"status": "working", "state_since": NOW - 600, "sid": "sid-a"}}))
    turns = folders["projects"] / "-tessa"
    turns.mkdir()
    write_jsonl(turns / "sid-a.jsonl", [USER_TURN])
    subs = turns / "sid-a" / "subagents"
    subs.mkdir(parents=True)
    (subs / "agent-s1.meta.json").write_text(json.dumps({
        "agentType": "coder", "description": "port the parser", "spawnDepth": 1, "parentAgentId": None,
        "finished": False, "inheritedWorktreePath": str(wt)}))
    write_jsonl(subs / "agent-s1.jsonl", [USER_TURN])
    os.utime(subs / "agent-s1.jsonl", (NOW - 13 * MIN, NOW - 13 * MIN))
    return {"teams_dir": folders["teams"], "projects_dir": folders["projects"],
            "metrics_dir": folders["metrics"], "slots_dir": folders["slots"]}


def silent_lane_snapshot(collect, root, wt, ps_text=""):
    herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                          panes=[{"pane_id": "p-a", "label": "tessa-a"}])
    return collect.collect(now=NOW, herdr=herdr, ps_text=ps_text, **silent_lane_fixture(root, wt))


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
        folders = dict(teams_dir=teams, now=NOW, herdr=ReadOnlyHerdr([], []), ps_text="", slots_dir=root / "slots",
                       metrics_dir=root / "metrics", projects_dir=root / "projects")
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
            snap = self.c.collect(teams_dir=teams, now=NOW, herdr=herdr, ps_text="", slots_dir=root / "slots",
                                  metrics_dir=root / "metrics", projects_dir=root / "projects")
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

    def test_a_silent_agent_with_a_cargo_build_in_its_worktree_is_not_stalled(self):
        # Guards the build half of the rule: a real build in the worktree is never a stall.
        wt = self.root / "wt-a"
        ps_text = f"  PID ELAPSED ARGS\n 3002 02:00 cargo build --manifest-path {wt}/Cargo.toml\n"
        snap = silent_lane_snapshot(self.c, self.root, wt, ps_text)
        self.assertFalse(lane_agent(snap)["flags"]["stalled"])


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
                "builds": {"slots": [], "queue": [], "warms": [], "largest": [], "procs": None},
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
        self.metrics, self.slots = root / "metrics", root / "slots"
        for d in (self.teams, self.projects, self.metrics, self.slots):
            d.mkdir()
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
        return self.c.collect(teams_dir=self.teams, now=at, herdr=herdr, ps_text=ps_text, slots_dir=self.slots,
                              metrics_dir=self.metrics, projects_dir=self.projects, cache=self.cache)

    def row(self, snap, key="a"):
        return next(s for s in snap["teams"][0]["sessions"] if s["key"] == key)

    def subagent(self, snap, agent_id="s1"):
        return next(a for a in self.row(snap)["agents"] if a["id"] == agent_id)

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


if __name__ == "__main__":
    unittest.main()
