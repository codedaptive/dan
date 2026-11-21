"""live_fields (work order teamslot, decision 7): what the deck takes from a live runner's queue-runner.json. Unit
tests: the pure function, with a stand-in for collect's finite."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.live_fields import live_fields  # noqa: E402


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


class LiveFieldsTests(unittest.TestCase):
    def test_live_fields(self):
        """(data, numbers, holds, what live_fields gives)."""
        rows = [
            ("finite numbers and bool holds are kept", {"used": 3, "budget": 8, "hold": True}, ("used", "budget"),
             ("hold",), {"used": 3, "budget": 8, "hold": True}),
            ("any other value is None", {"used": float("nan"), "hold": 1}, ("used", "budget"), ("hold",),
             {"used": None, "budget": None, "hold": None}),
            ("a teams object gives its valid entries",
             {"teams": {"moot": {"running": 2, "waiting": 1}, "bad": {"running": -1, "waiting": 0}}}, (), (),
             {"teams": {"moot": {"running": 2, "waiting": 1}}}),
            *((f"no teams key when teams is {data}", data, ("used",), (), {"used": None})
              for data in ({}, {"teams": None}, {"teams": [1]})),
        ]
        for name, data, numbers, holds, want in rows:
            with self.subTest(name):
                got = live_fields(data, numbers, holds, finite)
                self.assertEqual(got, want)
                for key, value in want.items():
                    if value is None or isinstance(value, bool):
                        self.assertIs(got[key], value, key)


if __name__ == "__main__":
    unittest.main()
