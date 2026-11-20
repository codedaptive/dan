"""turn_since_start (work order up-stagger): a start's first turn has run once its terminal has completed more turns
than when it was started there; a new terminal counts from 0. Unit tests on plain dicts."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.turn_since_start import turn_since_start  # noqa: E402


class TurnSinceStartTests(unittest.TestCase):
    def test_same_terminal_above_the_start_count_is_a_turn(self):
        self.assertIs(turn_since_start({"start_completion": 4, "start_term": "t1"}, 5, "t1"), True)

    def test_same_terminal_at_the_start_count_is_no_turn(self):
        self.assertIs(turn_since_start({"start_completion": 4, "start_term": "t1"}, 4, "t1"), False)

    def test_a_different_terminal_counts_from_zero(self):
        rec = {"start_completion": 4, "start_term": "t1"}
        self.assertIs(turn_since_start(rec, 1, "t2"), True)
        self.assertIs(turn_since_start(rec, 0, "t2"), False)

    def test_no_completion_count_is_no_turn(self):
        self.assertIs(turn_since_start({"start_completion": 0, "start_term": "t1"}, None, "t1"), False)

    def test_a_missing_start_count_counts_as_zero(self):
        self.assertIs(turn_since_start({"start_term": "t1"}, 1, "t1"), True)
        self.assertIs(turn_since_start({"start_term": "t1"}, 0, "t1"), False)

    def test_a_none_start_count_counts_as_zero(self):
        self.assertIs(turn_since_start({"start_completion": None, "start_term": "t1"}, 1, "t1"), True)


if __name__ == "__main__":
    unittest.main()
