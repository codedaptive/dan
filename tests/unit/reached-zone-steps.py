#!/opt/homebrew/bin/python3 -u
"""Choose ZIT or RIT steps without changing zone order."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_reached_zone_steps import reached_zone_steps


def zit(zone):
    return [(f"zit {zone}", f"test {zone}")]


def rits(zone):
    return [(f"rit {zone}", f"select {zone}")]


def test_reached_zone_steps():
    rows = [
        ("no-selector", ["b", "a", "c"], {"a"}, None, rits,
         [("zit b", "test b"), ("zit a", "test a"), ("zit c", "test c")]),
        ("selector", ["b", "a", "c"], {"a", "outside"}, "rit_", rits,
         [("rit b", "select b"), ("zit a", "test a"), ("rit c", "select c")]),
        ("empty-rits", ["b", "a"], {"a"}, "rit_", lambda zone: [], [("zit a", "test a")]),
    ]
    for case, zones, changed, selector, rits_for, expected in rows:
        assert reached_zone_steps(zones, changed, selector, zit, rits_for) == expected, case


if __name__ == "__main__":
    test_reached_zone_steps()
    print("all passed")
