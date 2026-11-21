"""class_chips (work order teamslot, decision 7): the BUILDS box's class chips. Unit tests: the pure function, with
stand-in readers for the renderer's number and dicts."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.deck.class_chips import class_chips  # noqa: E402


def number(x):
    return "?" if not isinstance(x, int) else str(x)


def dicts(items):
    return [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []


class ClassChipsTests(unittest.TestCase):
    def test_one_chip_per_class_running_over_ceiling(self):
        cases = (("running over ceiling", [{"class": "dev", "running": [{}, {}], "ceiling": 4}],
                  [[("dev", "teal bold"), (" 2/4", "dim")]]),
                 ("a ceiling of zero is infinity", [{"class": "full", "running": [], "ceiling": 0}],
                  [[("full", "teal bold"), (" 0/∞", "dim")]]),
                 ("running counts only what dicts keeps", [{"class": "pre", "running": [{}, "x", 3], "ceiling": 2}],
                  [[("pre", "teal bold"), (" 1/2", "dim")]]),
                 ("no name or ceiling", [{}], [[("?", "teal bold"), (" 0/?", "dim")]]),
                 ("in order", [{"class": "full", "ceiling": 0}, {"class": "dev", "ceiling": 3}],
                  [[("full", "teal bold"), (" 0/∞", "dim")], [("dev", "teal bold"), (" 0/3", "dim")]]))
        for name, classes, chips in cases:
            with self.subTest(name):
                self.assertEqual(class_chips(classes, number, dicts), chips)


if __name__ == "__main__":
    unittest.main()
