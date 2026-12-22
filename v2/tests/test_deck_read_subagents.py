# codechi:test rit
"""Tests for collect/read_subagents.py: a session's running and recently finished subagents."""
from loop_support import deck_inputs
import json
import os

from dan.testing.deck import NOW, iso
from deck_support import CollectReaderCase, assert_same, write_jsonl
from dan.deck.collect.cache import Cache
from dan.deck.collect.read_subagents import read_subagents


class CollectTests(CollectReaderCase):
    """read_subagents on a session's subagent files: their fields, and which are listed."""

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
        interrupt = {"type": "user", "message": {"content": [{"type": "text", "text": "[Request interrupted by user]"}]}}
        quoted = {"type": "user", "message": {"content": [{"type": "text",
                                                         "text": "note: [Request interrupted by user]"}]}}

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
        agent("f6", {"agentType": "coder", "finished": False}, [user, tool, interrupt], NOW - 50)
        agent("g7", {"agentType": "coder", "finished": False}, [user, tool, quoted], NOW - 60)
        return sdir

    def test_read_subagents(self):
        """Running agents and recently finished ones (d4 finished and e5 went silent 30000 s ago)."""
        sdir = self._subagents()
        cache = Cache()
        read_subagents(deck_inputs(), sdir, NOW, cache)
        got = {a["id"]: a for a in read_subagents(deck_inputs(), sdir, NOW, cache)}
        self.assertEqual(set(got), {"a1", "b2", "c3", "f6", "g7"})
        rows = [
            ("a running agent's fields", "a1",
             {"type": "coder", "description": "port the parser", "depth": 2, "parent": None, "finished": False,
              "worktree": "/t/wt-a", "last_write": NOW - 30, "last_state": "in-turn", "tokens": 122}),
            ("an ended turn, and depth and parent defaulted", "b2",
             {"last_state": "ended", "depth": 1, "parent": "a1", "worktree": None}),
            ("a finished agent's write time", "c3", {"finished": True, "last_write": NOW - 100}),
            ("an interrupted agent is finished", "f6", {"finished": True, "last_state": "?", "tokens": None}),
            ("the marker mid-text is not an interrupt", "g7", {"finished": False, "last_state": "in-turn"}),
        ]
        for name, agent_id, want in rows:
            with self.subTest(name):
                assert_same(self, {k: got[agent_id][k] for k in want}, want)
