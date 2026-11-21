"""teams_chips (work order teamslot, decision 7): the chips of the BUILDS teams row. Unit tests: the pure function
only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.teams_chips import teams_chips  # noqa: E402


class TeamsChipsTests(unittest.TestCase):
    def test_a_live_runner_with_teams_lists_them_busiest_first(self):
        teams = {"moot": {"running": 1, "waiting": 0}}
        cases = (("busiest first", {"state": "live", "teams": {"tessera": {"running": 1, "waiting": 0},
                                                               "moot": {"running": 8, "waiting": 3}}},
                  [[("teams", "dim")], [("moot", "bold"), (" 8 run 3 wait", "dim")],
                   [("tessera", "bold"), (" 1 run 0 wait", "dim")]]),
                 ("a count that is not a number", {"state": "live", "teams": {"-": {"running": "x"}}},
                  [[("teams", "dim")], [("-", "bold"), (" 0 run 0 wait", "dim")]]),
                 *((f"no row for {runner}", runner, [])
                   for runner in ({"state": "stale", "teams": teams}, {"teams": teams}, {"state": "live"},
                                  {"state": "live", "teams": {}}, {"state": "live", "teams": [teams]})))
        for name, runner, chips in cases:
            with self.subTest(name):
                self.assertEqual(teams_chips(runner), chips)


if __name__ == "__main__":
    unittest.main()
