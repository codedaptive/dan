# codechi:test rit
"""class_chips (work order teamslot, decision 7): the BUILDS box's class chips. Unit tests: the pure function, with
the renderer's dictionary filter and a stand-in number formatter."""
import unittest

from dan.deck.render._dicts import _dicts as dicts
from dan.deck.render.class_chips import class_chips


def number(x):
    return "?" if not isinstance(x, int) else str(x)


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
