"""runner_teams (work order teamslot, decision 7): the per-team job counts the deck takes from queue-runner.json's
"teams" object. Unit tests: the pure function only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.runner_teams import runner_teams  # noqa: E402


class RunnerTeamsTests(unittest.TestCase):
    def test_runner_teams(self):
        rows = [
            ("valid entries are kept as they are",
             {"moot": {"running": 8, "waiting": 3}, "-": {"running": 0, "waiting": 1}},
             {"moot": {"running": 8, "waiting": 3}, "-": {"running": 0, "waiting": 1}}),
            *((f"{value!r} is not an object", value, None)
              for value in (None, [], [{"running": 1, "waiting": 0}], "moot", 1, 1.5, True)),
            ("an empty object", {}, {}),
            ("bool counts are dropped", {"ok": {"running": 0, "waiting": 0}, "run": {"running": True, "waiting": 0},
                                         "wait": {"running": 0, "waiting": False}},
             {"ok": {"running": 0, "waiting": 0}}),
            ("negative counts are dropped", {"ok": {"running": 2, "waiting": 5}, "run": {"running": -1, "waiting": 0},
                                             "wait": {"running": 0, "waiting": -3}},
             {"ok": {"running": 2, "waiting": 5}}),
            ("missing or non-int counts are dropped",
             {"ok": {"running": 1, "waiting": 1}, "no_run": {"waiting": 2}, "no_wait": {"running": 1},
              "float": {"running": 1.0, "waiting": 0}, "text": {"running": 0, "waiting": "1"},
              "null": {"running": None, "waiting": 0}},
             {"ok": {"running": 1, "waiting": 1}}),
            ("values that are not objects are dropped",
             {"ok": {"running": 0, "waiting": 4}, "int": 4, "list": [1, 2], "null": None, "text": "running"},
             {"ok": {"running": 0, "waiting": 4}}),
            ("keys that are not strings are dropped",
             {"ok": {"running": 3, "waiting": 0}, 7: {"running": 1, "waiting": 1}, None: {"running": 1, "waiting": 1}},
             {"ok": {"running": 3, "waiting": 0}}),
            ("other fields of an entry are left out", {"moot": {"running": 2, "waiting": 1, "slot": "x"}},
             {"moot": {"running": 2, "waiting": 1}}),
        ]
        for name, value, want in rows:
            with self.subTest(name):
                got = runner_teams(value)
                if want is None:
                    self.assertIsNone(got)
                else:
                    self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
