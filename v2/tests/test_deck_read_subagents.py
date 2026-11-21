"""Tests for collect/read_subagents.py: a session's running and recently finished subagents."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import NOW, CollectReaderCase, assert_same, iso, write_jsonl  # noqa: E402
from codeteam2.deck.collect.read_subagents import read_subagents  # noqa: E402


class CollectTests(CollectReaderCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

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

    def test_read_subagents(self):
        """Running agents and recently finished ones (d4 finished and e5 went silent 30000 s ago)."""
        got = {a["id"]: a for a in read_subagents(self._subagents(), NOW)}
        self.assertEqual(set(got), {"a1", "b2", "c3"})
        rows = [
            ("a running agent's fields", "a1",
             {"type": "coder", "description": "port the parser", "depth": 2, "parent": None, "finished": False,
              "worktree": "/t/wt-a", "last_write": NOW - 30, "last_state": "in-turn", "tokens": 122}),
            ("an ended turn, and depth and parent defaulted", "b2",
             {"last_state": "ended", "depth": 1, "parent": "a1", "worktree": None}),
            ("a finished agent's write time", "c3", {"finished": True, "last_write": NOW - 100}),
        ]
        for name, agent_id, want in rows:
            with self.subTest(name):
                assert_same(self, {k: got[agent_id][k] for k in want}, want)


if __name__ == "__main__":
    unittest.main()
