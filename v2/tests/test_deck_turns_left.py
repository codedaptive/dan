"""Tests for collect/turns_left.py: the turns-left estimate over turn_stats' turns (SPEC-deck-motion B5,
DECISIONS 209)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import records_with_contexts, synthetic, user  # noqa: E402
from codeteam2.deck.collect.turn_stats import turn_stats  # noqa: E402
from codeteam2.deck.collect.turns_left import turns_left  # noqa: E402

# (case, records, window, turns left)
TURNS_LEFT = (
    ("window less context over the mean growth", records_with_contexts(100000, 110000, 120000, 130000), 200000, 7),
    ("the estimate is rounded down", records_with_contexts(100000, 103000), 200000, 32),
    ("growth over the last five turns only",
     records_with_contexts(10000, 50000, 100000, 110000, 120000, 130000, 140000), 200000, 6),
    ("growth after the last compaction", records_with_contexts(100000, 150000, "C", 20000, 30000, 40000), 200000, 16),
    ("one turn since the compaction", records_with_contexts(100000, 150000, "C", 20000), 200000, None),
    ("one turn", records_with_contexts(100000), 200000, None),
    ("no turns", [], 200000, None),
    ("no growth", records_with_contexts(50000, 50000, 50000), 200000, None),
    ("shrinking context", records_with_contexts(60000, 50000, 40000), 200000, None),
    ("no window", records_with_contexts(100000, 110000, 120000), None, None),
    ("context past the window", records_with_contexts(180000, 195000, 210000), 200000, 0),
    ("a synthetic reply leaves the estimate standing",
     records_with_contexts(100000, 110000, 120000) + [synthetic("s1"), user("retry"), synthetic("s2")], 200000, 8),
)


class TurnsTests(unittest.TestCase):
    """turns_left over turn_stats of transcript records."""

    def test_turns_left(self):
        for name, records, window, left in TURNS_LEFT:
            with self.subTest(name):
                self.assertEqual(turns_left(turn_stats(records), window), left)


if __name__ == "__main__":
    unittest.main()
