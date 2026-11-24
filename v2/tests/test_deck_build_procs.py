"""Tests for worktree build processes and their effect on stalled agents via model/agent_flags.py."""
import unittest

from codeteam2.deck.collect.build_procs import build_procs
from codeteam2.deck.collect.read_ps import read_ps
from codeteam2.deck.model.agent_flags import agent_flags


class CollectTests(unittest.TestCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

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
                procs = build_procs(read_ps(text), "/a/wt")
                self.assertEqual({p["pid"]: p["etime_s"] for p in procs}, want)

    def test_xcodebuild_keeps_silent_agent_from_stalling(self):
        rows = [
            ("xcodebuild", " 4001 03:00 /usr/bin/xcodebuild build -project /a/wt/App.xcodeproj\n", False),
            ("non-build process", " 4001 03:00 tail -f /a/wt/log\n", True),
        ]
        agent = {"id": "a1", "finished": False, "last_write": 100, "worktree": "/a/wt", "last_state": "in-turn"}
        sess = {"cwd": "/a/wt", "herdr": {"status": "working"}}
        for name, line, stalled in rows:
            with self.subTest(name):
                procs = build_procs(read_ps("  PID ELAPSED ARGS\n" + line), "/a/wt")
                flags = agent_flags(agent, [agent], sess, {"/a/wt": [p["pid"] for p in procs]}, 1000,
                                    {"stall_s": 720, "child_grace_s": 30})
                self.assertIs(flags["stalled"], stalled)
