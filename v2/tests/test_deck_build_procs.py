# codechi:test rit
"""Tests for worktree build processes and their effect on stalled agents via model/agent_flags.py."""
import unittest

from dan.deck.collect.build_procs import build_procs
from dan.deck.collect.read_ps import read_ps
from dan.deck.model.agent_flags import agent_flags


class CollectTests(unittest.TestCase):
    """build_procs on a ps listing: which processes belong to a worktree's build, and xcodebuild stops a stall."""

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
            ("swift-test-xcode counts as a build",
             "  PID ELAPSED ARGS\n"
             " 5001 03:00 /a/wt/bin/swift-test-xcode test\n",
             {5001: 180}),
            ("cargo-built ccting serve is not work",
             "  PID ELAPSED ARGS\n"
             " 5002 04:00 /a/wt/cargo-target/release/ccting serve --mcp\n",
             {}),
            ("ccting serve naming worktree is not work",
             "  PID ELAPSED ARGS\n"
             " 5003 05:00 /home/fixture/.local/bin/ccting serve --mcp /a/wt\n",
             {}),
            ("ccting builder naming worktree is not work",
             "  PID ELAPSED ARGS\n"
             " 5004 06:00 ccting builder /a/wt\n",
             {}),
            ("ccting naming a server form in its args is work",
             " 5005 01:00 ccting grep ccting serve /a/wt\n", {5005: 60}),
            ("git fsmonitor daemon is not work",
             " 5006 01:00 /usr/bin/git fsmonitor--daemon run /a/wt\n", {}),
            ("cargo watch is not work",
             " 5007 01:00 cargo watch -x test --manifest-path /a/wt/Cargo.toml\n", {}),
            ("ccting grep after -- naming a server form is work",
             " 5008 01:00 ccting grep -- ccting serve /a/wt\n", {5008: 60}),
            ("git grep after -- naming a server form is work",
             " 5009 01:00 git grep -- ccting serve /a/wt\n", {5009: 60}),
            ("pytest after -- naming a server form is work",
             " 5010 01:00 pytest -q -- ccting serve /a/wt\n", {5010: 60}),
            ("cargo test after -- naming a server form is work",
             " 5011 01:00 cargo test -- ccting serve /a/wt\n", {5011: 60}),
            ("ccting serve behind the disclaimer wrapper is not work",
             " 5012 01:00 /Applications/Claude.app/Contents/Helpers/disclaimer --pgroup -- "
             "/home/fixture/.local/bin/ccting serve --mcp /a/wt\n", {}),
            ("caffeinate wrapper's -- is not honoured: ccting serve is work",
             " 5014 01:00 caffeinate -- ccting serve /a/wt\n", {5014: 60}),
            ("cargo-watch as cargo runs it is not work",
             " 5013 01:00 /home/fixture/.cargo/bin/cargo-watch watch -x check --manifest-path /a/wt/Cargo.toml\n", {}),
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
