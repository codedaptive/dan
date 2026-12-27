# codechi:test rit
"""Tests for collect/_session_row.py through collect(): a session row keeps its fields and carries the tool trace,
the turns and turns left (SPEC-deck-motion B3-B5, DECISIONS 207-209)."""
from loop_support import deck_inputs
from dataclasses import replace
import json
from unittest.mock import Mock

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.testing import scheduler as loop
import unittest

import deck_support
from dan.testing.deck import NOW, iso
from deck_support import (
    BOUNDARY, assistant, records_with_contexts, seated, seat_state, silent_lane_fixture, tool_result, user, user_blocks,
    write_jsonl
)
from dan.deck.collect._read_new import TAIL

NEW_ROW_KEYS = {"turns", "turns_left"}
NEW_RECENT_KEYS = {"trace"}

BEFORE_ORC = {
    "agent": "tessa-orc", "agents": [], "api_error": None,
    "cache": {"expires_in_s": 1200.0, "hit_ratio": 0.9, "warm": True},
    "context": {"compactions": 0, "compactions_partial": False, "used_pct": 42.0, "window": 1000000},
    "cost": {"seat_today_partial": False, "seat_today_usd": 3.2, "session_usd": 3.2},
    "prompt_first_seen": None, "prompt_since": None, "effort": "high",
    "flags": {"api_error": False, "between_turns": True, "blocked": False, "blocked_for_s": None, "held": False,
              "permission_prompt": False, "permission_prompt_for_s": None,
              "waiting_on_finished_child": False},
    "herdr": {"since": NOW - 600, "status": "working"}, "idle_exit_in_s": None, "key": "orc",
    "mail": {"broadcasts": 0, "delivered_today": 0, "held": 0, "oldest_mail_s": None, "oldest_waiting_s": None,
             "waiting": 0},
    "model": "claude-opus", "name": "Orchestrator", "role": "orc", "sid": "sid-orc", "team": "tessa",
    "transcript_state": "ended", "worktree": None}
BEFORE_ORC_RECENT = {"tools": [],
                     "messages": [{"dir": "out", "kind": "REQUEST", "peer": "Coord-a", "text": "check the dialog"}]}
VOLATILE = {"cwd", "transcript_mtime", "recent"}


class SessionRowExistingKeysTests(unittest.TestCase):
    """Check the orchestrator's expected fields and the trace, turns and turns-left fields in CollectEndToEndCase's fixture."""

    def setUp(self):
        fixture = deck_support.CollectEndToEndCase()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.orc = fixture._session(fixture._team("tessa"), "Orchestrator")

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
        root = loop.root / loop.clock.new_sid()
        folders = silent_lane_fixture(root, root / "wt")
        transcript = folders["projects_dir"] / "-tessa" / "sid-a.jsonl"
        write_jsonl(transcript, records)
        cwd = root / "team-tessa" / "workcrews" / "a" / "tessa-exchange-a"
        write_jsonl(folders["metrics_dir"] / f"{cwd.name}.jsonl", [{
            "ts": iso(NOW - 60), "session_id": "sid-a", "cwd": str(cwd),
            "raw": {"session_id": "sid-a", "context_window": {"used_percentage": 10.0,
                                                              "context_window_size": 200000}}}])
        ports, _, addresses = seated(deck_inputs(), {"a": "working"})
        seat_state(root / "team-tessa" / "team" / "v2" / "state.json", addresses)
        snap = self.c.collect(ports, now=NOW, ps_text="", **folders)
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


@pytest.mark.parametrize("scenario,expected,since,errors,idle_exit", [
    ("idle", "idle", None, 0, None),
    ("working", "working", NOW - 600, 0, None),
    ("done", "done", None, 0, None),
    ("blocked", "blocked", None, 0, None),
    ("error", "error", NOW - 600, 0, 3000.0),
    ("error-keep-awake", "error", NOW - 600, 0, None),
    ("error-mail-waiting", "error", NOW - 600, 0, None),
    ("error-expired", "error", NOW - 4000, 0, 0.0),
    ("unreported", "unknown", None, 0, None),
    ("finished", "absent", None, 0, None),
    ("finished-listed", "absent", None, 0, None),
    ("removed", "absent", None, 0, None),
    ("missing-address", "absent", None, 0, None),
    ("other-address-same-labels", "absent", None, 0, None),
    ("ended-live", "absent", None, 0, None),
    ("unavailable", "?", None, 1, None),
    ("list-error", "?", None, 1, None),
    ("absent-no-sid", None, None, 0, None),
    ("absent-old", None, None, 0, None),
], ids=["idle", "working", "done", "blocked", "error", "error-keep-awake", "error-mail-waiting", "error-expired",
        "unreported", "finished", "finished-listed", "removed", "missing-address", "other-address-same-labels",
        "ended-live", "unavailable", "list-error", "absent-no-sid", "absent-old"])
def test_collect_terminal_seat_status(tmp_path, monkeypatch, scenario, expected, since, errors, idle_exit):
    from dan.deck.collect.snapshot import collect

    monkeypatch.setattr("loop_support.volume_reading", lambda path: 100.0)
    folders = silent_lane_fixture(tmp_path, tmp_path / "wt")
    with (folders["teams_dir"] / "tessa.toml").open("a") as manifest:
        manifest.write('\n[v2]\nidle_exit_h = 1\n')
        if scenario == "error-keep-awake":
            manifest.write('keep_awake = ["a"]\n')
    terminals = FakeTerminals()
    terminal = terminals.run("tessa-a", str(tmp_path), ["agent"], {"dan.team": "tessa", "dan.seat": "a"})
    record = {"sid": "sid-a", "status": "working", "state_since": NOW - 600, "address": terminal.address}
    if scenario.startswith("error"):
        record.update(status="error", state_since=since)
    if scenario in {"idle", "working", "done", "blocked"} or scenario.startswith("error"):
        terminals.report(terminal.address, "error" if scenario.startswith("error") else scenario,
                         "permission" if scenario == "blocked" else None)
    if scenario in {"finished", "finished-listed", "removed"}:
        terminals.exit(terminal.address, 0)
    if scenario == "removed":
        terminals.rm(terminal.address)
    if scenario in {"missing-address", "absent-no-sid", "absent-old"}:
        del record["address"]
    if scenario == "other-address-same-labels":
        record["address"] = "some-other-address"
    if scenario == "ended-live":
        record["ended_at"] = NOW - 60
    if scenario == "absent-no-sid":
        del record["sid"]
    if scenario == "absent-old":
        record["state_since"] = NOW - 3601
    state = tmp_path / "team-tessa" / "team" / "v2" / "state.json"
    state.write_text(json.dumps({"a": record}))
    terminals.list = Mock(wraps=terminals.list, side_effect=TerminalError("unavailable") if scenario == "list-error" else None)
    if scenario == "finished-listed":
        terminals.list.return_value = [terminals.get(terminal.address)]
    ports = deck_inputs()
    if scenario == "error-mail-waiting":
        from contextlib import closing
        from dan.adapters.mailstore import SqliteMailStore

        with closing(SqliteMailStore(state.parent / "messages.db", files=ports.files, clock=ports.clock)) as store:
            store.add("general", "Orc", "REQUEST", "Coord-a", "a", "work")
    sessions = []

    def open_terminals(session):
        sessions.append(session)
        return None if scenario == "unavailable" else terminals

    ports = replace(ports, open_terminals=open_terminals)
    snap = collect(ports, now=NOW, ps_text="", **folders)
    assert sessions == ["dan-tessa"]
    rows = [row for team in snap["teams"] for row in team["sessions"] if row["key"] == "a"]
    assert len(rows) == (0 if expected is None else 1)
    if rows:
        assert rows[0]["herdr"] == {"status": expected, "since": since}
        if scenario == "error-mail-waiting":
            assert rows[0]["mail"]["waiting"] == 1
        assert rows[0]["idle_exit_in_s"] == idle_exit
    assert len(snap["errors"]) == errors
    if errors:
        assert snap["errors"][0].startswith("terminals dan-tessa: ")
    assert terminals.list.call_count == (0 if scenario == "unavailable" else 1)
