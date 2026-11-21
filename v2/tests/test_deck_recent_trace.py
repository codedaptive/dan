"""Tests for collect/recent_trace.py: the tool trace over transcript records (SPEC-deck-motion B3, DECISIONS 207)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import assistant, tool_result, user, user_blocks  # noqa: E402
from codeteam2.deck.collect.recent_trace import recent_trace  # noqa: E402

# (case, records, n or None for the default, the trace)
TRACES = (
    ("the last twelve tool names oldest first", [assistant(f"m{i}", tools=(f"tool{i}",)) for i in range(15)], None,
     [f"tool{i}" for i in range(3, 15)]),
    ("fewer than twelve, from assistant records only",
     [user(), assistant("m1", tools=("Read", "Grep")), user_blocks(tool_result()),
      {"type": "user", "message": {"content": [{"type": "tool_use", "name": "NotMine"}]}},
      assistant("m2", tools=("Edit",))], None, ["Read", "Grep", "Edit"]),
    ("n bounds the trace", [assistant("m1", tools=("Read", "Grep", "Edit", "Bash"))], 2, ["Edit", "Bash"]),
    ("no tool calls", [user(), assistant("m1")], None, []),
    ("no records", [], None, []),
)


class TurnsTests(unittest.TestCase):
    """recent_trace over transcript records."""

    def test_recent_trace(self):
        for name, records, n, trace in TRACES:
            with self.subTest(name):
                got = recent_trace(records) if n is None else recent_trace(records, n=n)
                self.assertEqual(got, trace)


if __name__ == "__main__":
    unittest.main()
