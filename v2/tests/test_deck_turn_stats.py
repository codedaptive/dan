"""Tests for collect/turn_stats.py: the per-turn output tokens over transcript records (SPEC-deck-motion B4,
DECISIONS 208). A turn from turn_stats is {"output": tokens, "context": tokens}; a compaction is
{"compacted": True}."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import (BOUNDARY, assistant, outputs, synthetic, text, tool_result, user,  # noqa: E402
                          user_blocks)
from codeteam2.deck.collect.turn_stats import turn_stats  # noqa: E402


def meta_user(content="Base directory for this skill: /x"):
    """What Claude Code writes mid-turn when a skill loads."""
    return {"type": "user", "isMeta": True, "message": {"role": "user", "content": content}}


def contexts(entries):
    return [t["context"] for t in entries]


def output_and_context(entries):
    return [(t["output"], t["context"]) for t in entries]


def count_and_first_output(entries):
    return len(entries), entries[0]["output"]


def thirteen_turns_with_a_compaction_after_the_tenth():
    records = []
    for i in range(1, 14):
        records += [user(), assistant(f"m{i}", out=i)]
        if i == 10:
            records.append(BOUNDARY)
    return records


BARE = {"type": "assistant", "message": {"role": "assistant", "content": [text()]}}

# (case, records, what of the entries is compared, its value)
TURN_STATS = (
    ("a tool result continues the turn and a prompt starts one",
     [user(), assistant("m1", out=10, tools=("Read",)), user_blocks(tool_result()), assistant("m2", out=20),
      user("next"), assistant("m3", out=5)], outputs, [30, 5]),
    ("a user record with text beside tool results starts a turn",
     [user(), assistant("m1", out=10), user_blocks(tool_result(), text("and also")), assistant("m2", out=4),
      user_blocks(text("plain blocks")), assistant("m3", out=2)], outputs, [10, 4, 2]),
    ("a message id repeated across records is counted once",
     [user(), assistant("m1", out=40, tools=("Read",)), assistant("m1", out=40, tools=("Edit",)),
      assistant("m2", out=2)], outputs, [42]),
    ("context is input plus cache read plus cache creation of the last usage",
     [user(), assistant("m1", out=1, inp=10, read=1000, create=5), user_blocks(tool_result()),
      assistant("m2", out=1, inp=20, read=2000, create=30)], contexts, [2050]),
    ("a compaction is an entry in sequence", [user(), assistant("m1", out=3), BOUNDARY, user(), assistant("m2", out=4)],
     outputs, [3, {"compacted": True}, 4]),
    ("only the last twelve entries, compactions included", thirteen_turns_with_a_compaction_after_the_tenth(), outputs,
     [3, 4, 5, 6, 7, 8, 9, 10, {"compacted": True}, 11, 12, 13]),
    ("records without usage are tolerated",
     [user(), BARE, assistant("m2", out=6), user("next"), BARE, {"type": "assistant"}], count_and_first_output, (2, 6)),
    ("no records", [], outputs, []),
    ("a meta user record continues the turn",
     [user(), assistant("m1", out=10), meta_user(), assistant("m2", out=5), meta_user([text("skill body")]),
      assistant("m3", out=1), user("next"), assistant("m4", out=2)], outputs, [16, 2]),
    ("a synthetic reply is not the turn's last usage",
     [user(), assistant("m1", out=10, inp=5000, read=40000), synthetic("s1")], output_and_context, [(10, 45000)]),
    ("a turn answered only by synthetic replies is not listed",
     [user(), assistant("m1", out=3), user("retry"), synthetic("s1"), synthetic("s2"), user("again"),
      assistant("m2", out=4)], outputs, [3, 4]),
)


class TurnsTests(unittest.TestCase):
    """turn_stats over transcript records."""

    def test_turn_stats(self):
        for name, records, part, value in TURN_STATS:
            with self.subTest(name):
                self.assertEqual(part(turn_stats(records)), value)


if __name__ == "__main__":
    unittest.main()
