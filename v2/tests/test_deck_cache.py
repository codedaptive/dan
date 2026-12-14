"""Tests for collect/cache.py: several collect() calls over one Cache, each source changed on disk between them.
CacheRefreshCase (deck_support) holds the fixture team and the refresh helpers. Each expected value is a literal or
comes from a plain read of the files (last_records, the scheduler's transcript_state), never from a second refresh.
"""
import copy
import importlib
import json
import os
from pathlib import Path
from unittest.mock import patch

from codeteam2.deck.collect._read_new import TAIL
from codeteam2.deck.collect.cache import RECENT_END_S
from codeteam2.deck.collect.recent_tools import recent_tools
from dan.testing import scheduler as loop
from deck_support import (
    BOUNDARY,
    MIN,
    NOW,
    USER_TURN,
    CacheRefreshCase,
    append_text,
    clear_queue_env,
    iso,
    last_records,
    metrics_row,
    write_jsonl,
    write_subagent,
)


class CacheRefreshTests(CacheRefreshCase):
    """Several collect() calls over one Cache, `now` moved forward (NOW, NOW+2, NOW+5, NOW+6). Each source is changed
    on disk and the next refresh within its cadence must show it: state.json and ps every refresh, messages and the
    session sources every 5 s. Lane a is working in herdr; its subagent s1 has been silent for 13 minutes in wt."""

    def test_unchanged_transcript_cwd_reads_each_metrics_candidate_once(self):
        launch = Path(self.row(self.refresh(NOW))["cwd"])
        write_jsonl(self.transcript, [{**USER_TURN, "cwd": str(launch)}])
        self.touch(self.transcript, NOW + 1)
        write_jsonl(self.metrics / f"{launch.name}.jsonl", [metrics_row("sid-a", NOW, 1.25, launch)])
        with patch("codeteam2.deck.collect._session_sources.read_metrics",
                   wraps=importlib.import_module("codeteam2.deck.collect.read_metrics").read_metrics) as read_metrics:
            row = self.row(self.refresh(NOW + 5))
        self.assertEqual(row["cost"]["session_usd"], 1.25)
        self.assertEqual(read_metrics.call_count, 1)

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
        with patch("dan.scheduler.transcript_scan.read_tail", side_effect=AssertionError("state reread")):
            snap = self.refresh(NOW + 5)
        row = next((s for s in snap["teams"][0]["sessions"] if s["key"] == "a"), {})
        self.assertEqual(row.get("transcript_state"), "in-turn", snap["teams"][0])
        self.assertEqual(row["recent"]["tools"], [{"name": "Read", "summary": "/new"}])
        self.assertEqual((row["agents"][0]["last_state"], row["agents"][0]["tokens"]), ("in-turn", 10))

    def test_incremental_tails_match_fresh_cache_and_oracles(self):
        from dan.scheduler.transcript_state import transcript_state

        agent_path = self.subs / "agent-s1.jsonl"
        tool = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "/one"}}],
            "usage": {"input_tokens": 12, "cache_read_input_tokens": 3, "output_tokens": 2}}}
        initial = json.dumps({"type": "user", "message": {"content": "x" * (TAIL + 50)}}) + "\n"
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
            records = last_records(agent_path)
            turns = [r for r in records if r.get("type") in ("user", "assistant")]
            last = turns[-1] if turns else {}
            content = (last.get("message") or {}).get("content") or []
            state = "?" if not turns else "ended" if last["type"] == "assistant" and not any(
                isinstance(b, dict) and b.get("type") == "tool_use" for b in content) else "in-turn"
            usage = next(((r.get("message") or {}).get("usage") for r in reversed(turns)
                          if r["type"] == "assistant" and (r.get("message") or {}).get("usage")), None)
            tokens = None if usage is None else sum(usage.get(k) or 0 for k in
                ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
            files = loop.files
            loop.write(self.transcript, Path(self.transcript).read_bytes())
            oracle = (transcript_state(files, self.transcript, tail=TAIL)[0],
                      recent_tools(last_records(self.transcript)), [(state, tokens)])
            self.assertEqual(warm, oracle)
            self.assertEqual(fresh, oracle)

        check(NOW)
        user = {"type": "user", "cwd": str(self.wt), "message": {"content": "café"}}
        partial = json.dumps({"type": "system", "subtype": "turn_duration"})
        appends = [json.dumps(tool) + "\n", json.dumps(user, ensure_ascii=False) + "\n",
                   json.dumps({"type": "system", "subtype": "turn_duration"}) + "\n",
                   json.dumps(BOUNDARY) + "\n", json.dumps({"type": "user", "message": {"content": "a b"}},
                   ensure_ascii=False) + "\n", "not json\n", partial, "\n",
                   json.dumps({"type": "user", "message": {"content": "z" * (TAIL + 1)}}) + "\n"]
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
        # CacheRefreshCase's setUp fixes free space at 100 GiB (quiet_disk_free), so the host's free disk cannot raise
        # disk_low (under model.THRESHOLDS["disk_red_gb"]) into the alerts. test_deck_model's
        # test_derive_raises_alerts covers the alert itself.
        agent_path = self.subs / "agent-s1.jsonl"
        mid = self.store.add("general", "Orc-Tessa", "REQUEST", "Coord-a", "a", "check the dialog")
        self.store.db.execute("UPDATE messages SET ts=? WHERE id=?", (iso(NOW - 60), mid))
        write_jsonl(self.transcript, [{**USER_TURN, "cwd": str(self.wt)}])
        write_jsonl(self.metrics / "wt-a.jsonl", [metrics_row("sid-a", NOW - 30, 1.25, self.wt)])
        self.touch(self.transcript, NOW - 10)
        self.touch(agent_path, NOW - 20)
        snap = self.refresh(NOW, ps_text="  PID ELAPSED ARGS\n")
        # Only volatile values are normalised: temp root is random, took_s is elapsed wall time,
        # free_gb is the patched 100.0 (the golden holds None), and started is the filesystem's creation time.
        def normalised(snapshot):
            snapshot = copy.deepcopy(snapshot)
            snapshot["took_s"] = 0
            snapshot["volume"]["free_gb"] = None
            for team in snapshot["teams"]:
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
        warm_snap = self.refresh(NOW + 5, ps_text="  PID ELAPSED ARGS\n")
        self.cache = self.c.Cache()
        fresh_snap = self.refresh(NOW + 5, ps_text="  PID ELAPSED ARGS\n")
        # The warm cache's whole snapshot equals a cold Cache's over the same files (took_s is wall time, so zeroed).
        warm_snap["took_s"] = fresh_snap["took_s"] = 0
        self.assertEqual(warm_snap, fresh_snap)
        warm, fresh = self.row(warm_snap), self.row(fresh_snap)
        # The appended turn is a pending Read of /new, and the agent's only usage is its 4 input tokens.
        for name, row in (("warm", warm), ("fresh", fresh)):
            with self.subTest(name):
                self.assertEqual((row["transcript_state"], row["recent"]["tools"],
                                  [(a["last_state"], a["tokens"]) for a in row["agents"]], row["mail"]["waiting"]),
                                 ("in-turn", [{"name": "Read", "summary": "/new"}], [("in-turn", 4)], 1))

    def test_an_unchanged_refresh_two_seconds_later_gives_the_same_values(self):
        first = self.row(self.refresh(NOW))
        second = self.row(self.refresh(NOW + 2))
        for row in (first, second):
            self.assertEqual(self.summary(row), self.quiet())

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
        write_subagent(self.subs, "s2", self.wt, finished=False, last_write=NOW + 2)
        self.touch(self.subs, NOW + 2)
        self.refresh(NOW + 2)
        self.assertEqual([a["id"] for a in self.row(self.refresh(NOW + 5))["agents"]], ["s1", "s2"])

    def test_a_state_json_change_shows_on_the_next_refresh(self):
        before = self.row(self.refresh(NOW))
        self.assertEqual(before["herdr"]["since"], NOW - 600)
        self.assertFalse(before["flags"]["typing"])
        self.state.write_text(json.dumps(
            {"a": {"status": "working", "state_since": NOW + 1, "sid": "sid-a", "draft_since": NOW + 1,
                   "prompt_first_seen": NOW - 900, "prompt_since": NOW - 720}}))
        self.touch(self.state, NOW + 2)
        after = self.row(self.refresh(NOW + 2))
        self.assertEqual(after["herdr"]["since"], NOW + 1)
        self.assertEqual(after["draft_since"], NOW + 1)
        self.assertTrue(after["flags"]["typing"])
        self.assertEqual(after.get("prompt_since"), NOW - 720)
        self.assertEqual(after.get("prompt_first_seen"), NOW - 900)
        self.assertEqual((after["flags"].get("permission_prompt"), after["flags"].get("permission_prompt_for_s")),
                         (True, 902))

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
        second = self.row(self.refresh(NOW + RECENT_END_S + 60))
        # dict.keys(), not `in`: a _Kept membership test would stamp the key as used again.
        self.assertNotIn(ghost_run, dict.keys(self.cache.runs))
        self.assertNotIn(ghost_meta, dict.keys(self.cache.metas))
        self.assertIn(("session", "tessa", "a", "sid-a"), dict.keys(self.cache.runs))
        self.assertIn(str(self.subs / "agent-s1.meta.json"), dict.keys(self.cache.metas))
        for row in (first, second):
            self.assertEqual(self.summary(row), self.quiet())

    def quiet(self):
        """The fixture's summary while nothing changes: lane a working since NOW - 600, its transcript one user turn
        (in turn, no tools), no mail, and s1 in turn with no usage, last written 13 minutes before NOW."""
        return {"transcript_state": "in-turn", "transcript_mtime": self.transcript.stat().st_mtime,
                "herdr": {"status": "working", "since": NOW - 600},
                "mail": {"waiting": 0, "held": 0, "delivered_today": 0, "oldest_waiting_s": None, "broadcasts": 0,
                         "oldest_mail_s": None},
                "recent": {"tools": [], "trace": [], "messages": []},
                "agents": [("s1", False, "in-turn", NOW - 13 * MIN, None)]}
