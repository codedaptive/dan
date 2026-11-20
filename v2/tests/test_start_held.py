"""start_held (work order start-agent-check): the next start waits while another session's start has not shown its
first turn, for at most START_STAGGER_S. Unit tests: the pure function only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_held import START_STAGGER_S, start_held  # noqa: E402

NOW = 1_000_000.0


class StartHeldTests(unittest.TestCase):
    def test_the_bounded_wait_is_thirty_seconds(self):
        self.assertEqual(START_STAGGER_S, 30)

    def test_nothing_starting_holds_nothing(self):
        self.assertIsNone(start_held({}, "b", NOW))
        self.assertIsNone(start_held({"a": {}}, "b", NOW))

    def test_another_start_without_its_first_turn_holds(self):
        st = {"a": {"starting_at": NOW - 10, "first_turn_seen": False}}
        self.assertEqual(start_held(st, "b", NOW), "a")

    def test_a_missing_first_turn_field_counts_as_not_seen(self):
        self.assertEqual(start_held({"a": {"starting_at": NOW - 10}}, "b", NOW), "a")

    def test_its_own_start_never_holds_it(self):
        st = {"b": {"starting_at": NOW - 10, "first_turn_seen": False}}
        self.assertIsNone(start_held(st, "b", NOW))

    def test_a_start_whose_first_turn_showed_holds_nothing(self):
        st = {"a": {"starting_at": NOW - 10, "first_turn_seen": True}}
        self.assertIsNone(start_held(st, "b", NOW))

    def test_the_wait_ends_at_thirty_seconds(self):
        self.assertEqual(start_held({"a": {"starting_at": NOW - 29.5}}, "b", NOW), "a")
        self.assertIsNone(start_held({"a": {"starting_at": NOW - 30}}, "b", NOW))
        self.assertIsNone(start_held({"a": {"starting_at": NOW - 600}}, "b", NOW))

    def test_a_start_made_later_in_the_same_tick_holds(self):
        # The tick's now is read before its starts; a start in that tick is stamped after it.
        self.assertEqual(start_held({"a": {"starting_at": NOW + 2}}, "b", NOW), "a")

    def test_no_start_time_holds_nothing(self):
        self.assertIsNone(start_held({"a": {"starting_at": None, "first_turn_seen": False}}, "b", NOW))
        self.assertIsNone(start_held({"a": {"starting_at": 0, "first_turn_seen": False}}, "b", NOW))

    def test_the_newest_start_is_named(self):
        st = {"a": {"starting_at": NOW - 20}, "c": {"starting_at": NOW - 5}, "d": {"starting_at": NOW - 12},
              "e": {"starting_at": NOW - 1, "first_turn_seen": True}}
        self.assertEqual(start_held(st, "b", NOW), "c")


if __name__ == "__main__":
    unittest.main()
