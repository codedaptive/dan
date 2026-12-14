"""Tests for collect/_session_row.py through collect(): a session row keeps its fields and carries the tool trace,
the turns and turns left (SPEC-deck-motion B3-B5, DECISIONS 207-209)."""
from conftest import deck_inputs
import json
import tempfile
import unittest
from pathlib import Path

import deck_support
from dan.testing.deck import NOW, ReadOnlyHerdr, iso
from deck_support import (
    BOUNDARY, assistant, records_with_contexts, silent_lane_fixture, tool_result, user, user_blocks,
    write_jsonl
)
from dan.deck.collect._read_new import TAIL

NEW_ROW_KEYS = {"turns", "turns_left"}
NEW_RECENT_KEYS = {"trace"}

# Expected nonvolatile Orc-Tessa fields from IntegrationTests' fixture; cwd, transcript_mtime and the mail's time
# depend on the temporary folder and clock, so they are checked separately.
BEFORE_ORC = {
    "agent": "tessa-orc", "agents": [], "api_error": None,
    "cache": {"expires_in_s": 1200.0, "hit_ratio": 0.9, "warm": True},
    "context": {"compactions": 0, "compactions_partial": False, "used_pct": 42.0, "window": 1000000},
    "cost": {"seat_today_partial": False, "seat_today_usd": 3.2, "session_usd": 3.2},
    "draft_since": None, "prompt_first_seen": None, "prompt_since": None, "effort": "high",
    "flags": {"api_error": False, "between_turns": True, "blocked": False, "blocked_for_s": None, "held": False,
              "permission_prompt": False, "permission_prompt_for_s": None,
              "typing": False, "waiting_on_finished_child": False},
    "herdr": {"since": NOW - 600, "status": "working"}, "idle_exit_in_s": None, "key": "orc",
    "mail": {"broadcasts": 0, "delivered_today": 0, "held": 0, "oldest_mail_s": None, "oldest_waiting_s": None,
             "waiting": 0},
    "model": "claude-opus", "name": "Orc-Tessa", "role": "orc", "sid": "sid-orc", "team": "tessa",
    "transcript_state": "ended", "worktree": None}
BEFORE_ORC_RECENT = {"tools": [],
                     "messages": [{"dir": "out", "kind": "REQUEST", "peer": "Coord-a", "text": "check the dialog"}]}
VOLATILE = {"cwd", "transcript_mtime", "recent"}


class SessionRowExistingKeysTests(unittest.TestCase):
    """Check Orc-Tessa's expected fields and the trace, turns and turns-left fields in CollectEndToEndCase's fixture."""

    def setUp(self):
        fixture = deck_support.CollectEndToEndCase()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.orc = fixture._session(fixture._team("tessa"), "Orc-Tessa")

    def test_every_existing_key_keeps_its_value_and_the_row_gains_trace_turns_and_turns_left(self):
        self.assertEqual(set(self.orc) - NEW_ROW_KEYS, set(BEFORE_ORC) | VOLATILE)
        self.assertEqual({k: self.orc[k] for k in BEFORE_ORC}, BEFORE_ORC)
        self.assertTrue(self.orc["cwd"].endswith("/repo-tessa"), self.orc["cwd"])
        self.assertIsInstance(self.orc["transcript_mtime"], float)
        recent = self.orc["recent"]
        self.assertEqual(set(recent) - NEW_RECENT_KEYS, set(BEFORE_ORC_RECENT))
        self.assertEqual(recent["tools"], BEFORE_ORC_RECENT["tools"])
        self.assertEqual([{k: v for k, v in m.items() if k != "ts"} for m in recent["messages"]],
                         BEFORE_ORC_RECENT["messages"])
        self.assertTrue(NEW_ROW_KEYS <= set(self.orc), sorted(self.orc))
        self.assertTrue(NEW_RECENT_KEYS <= set(self.orc["recent"]), sorted(self.orc["recent"]))
        self.assertEqual(self.orc["recent"]["trace"], [])
        self.assertTrue(all(type(t) is int or t == {"compacted": True} for t in self.orc["turns"]), self.orc["turns"])
        self.assertIsNone(self.orc["turns_left"])


class SessionRowTurnsTests(unittest.TestCase):
    """collect() over a fresh silent_lane_fixture per case, the lane's transcript and status-line log replaced."""

    def setUp(self):
        from dan.deck.collect import snapshot as collect
        self.c = collect
        deck_support.quiet_disk_free(self)

    def row(self, records):
        """The lane's session row and its transcript's size in bytes, with a status-line window of 200000."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        folders = silent_lane_fixture(root, root / "wt")
        transcript = folders["projects_dir"] / "-tessa" / "sid-a.jsonl"
        write_jsonl(transcript, records)
        cwd = root / "team-tessa" / "workcrews" / "a" / "tessa-exchange-a"
        write_jsonl(folders["metrics_dir"] / f"{cwd.name}.jsonl", [{
            "ts": iso(NOW - 60), "session_id": "sid-a", "cwd": str(cwd),
            "raw": {"session_id": "sid-a", "context_window": {"used_percentage": 10.0,
                                                              "context_window_size": 200000}}}])
        herdr = ReadOnlyHerdr(agents=[{"pane_id": "p-a", "name": "tessa-a", "agent_status": "working"}],
                              panes=[{"pane_id": "p-a", "label": "tessa-a"}])
        snap = self.c.collect(deck_inputs(), now=NOW, herdr=herdr, ps_text="", **folders)
        json.dumps(snap)
        return snap["teams"][0]["sessions"][0], transcript.stat().st_size

    def test_the_row_carries_the_trace_the_turns_and_turns_left(self):
        filler = {"type": "system", "subtype": "turn_duration", "pad": "x" * (TAIL + 4096)}
        cases = (("the trace and the turns with their compaction",
                  [user(), assistant("m1", out=100, tools=("Read",)), assistant("m1", out=100, tools=("Edit",)),
                   user_blocks(tool_result()), assistant("m2", out=30), BOUNDARY,
                   user("next"), assistant("m3", out=7, tools=("Bash",))],
                  {"trace": ["Read", "Edit", "Bash"], "turns": [130, {"compacted": True}, 7]}),
                 ("turns left from the status line's window", records_with_contexts(100000, 110000, 120000),
                  {"turns_left": 8}),
                 ("only the turns in the last 64 KB of the transcript",
                  [user(), assistant("m0", out=999, tools=("Grep",)), filler,
                   user("next"), assistant("m1", out=5, tools=("Bash",))],
                  {"turns": [5], "trace": ["Bash"]}))
        for name, records, want in cases:
            with self.subTest(name):
                s, size = self.row(records)
                if filler in records:
                    self.assertGreater(size, TAIL)
                got = {"trace": s.get("recent", {}).get("trace"), "turns": s.get("turns"),
                       "turns_left": s.get("turns_left")}
                self.assertEqual({key: got[key] for key in want}, want)
