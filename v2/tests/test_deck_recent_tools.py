"""Tests for collect/recent_tools.py: the last tool uses in transcript records."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.collect.recent_tools import recent_tools  # noqa: E402


class Unvisited(dict):
    """A record or block recent_tools must never look at: any read of it fails the test."""

    def get(self, key, default=None):
        raise AssertionError(f"visited older item: {key}")


def tool_use(name, tool_input=None):
    return {"type": "assistant",
            "message": {"content": [{"type": "tool_use", "name": name, "input": tool_input or {}}]}}


class CollectTests(unittest.TestCase):
    """The collect package: each reader on fixture files. A failing source gives None or "?", never an exception."""

    def test_recent_tools(self):
        """The last n tool uses, each with the first 60 characters of its input; older items are never read."""
        last_two = [{"name": "Read", "summary": "/tmp/a"}, {"name": "Bash", "summary": "pwd"}]
        rows = [
            ("the last n tool uses", [tool_use(f"t{i}") for i in range(7)] + [{"type": "user",
                                                                              "message": {"content": "ok"}}], 5,
             [{"name": f"t{i}", "summary": ""} for i in range(2, 7)]),
            ("the summary is the first 60 characters of the input",
             [tool_use("Bash", {"command": "c" * 100}), tool_use("Read", {"file_path": "/a/b.py"}), tool_use("Glob")],
             5, [{"name": "Bash", "summary": "c" * 60}, {"name": "Read", "summary": "/a/b.py"},
                 {"name": "Glob", "summary": ""}]),
            # A full walk reaches these sentinels even if it slices the same last two calls afterward.
            ("stops before an older record",
             [Unvisited(type="assistant"), tool_use("Read", {"file_path": "/tmp/a"}),
              tool_use("Bash", {"command": "pwd"})],
             2, last_two),
            ("stops before an older block",
             [{"type": "assistant", "message": {"content": [
                 Unvisited(type="tool_use"),
                 {"type": "tool_use", "name": "Read", "input": {"file_path": "/tmp/a"}},
                 {"type": "tool_use", "name": "Bash", "input": {"command": "pwd"}}]}}],
             2, last_two),
        ]
        for name, records, n, want in rows:
            with self.subTest(name):
                self.assertEqual(recent_tools(records, n=n), want)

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
                    self.assertEqual(recent_tools(records, n), calls[-n:])


if __name__ == "__main__":
    unittest.main()
