#!/usr/bin/env python3
"""Manifest switch accepts only a stripped representation of one."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_kinds_switch import kinds_by_name


class KindsSwitchTests(unittest.TestCase):
    def test_kinds_by_name(self):
        rows = [
            *((f"enabled-{value!r}", {"CODETEAM_KINDS_BY_NAME": value}, True) for value in ("1", " 1 ", 1)),
            ("missing", {}, False),
            *((f"disabled-{value!r}", {"CODETEAM_KINDS_BY_NAME": value}, False)
              for value in ("", "0", "true", "yes", "11")),
        ]
        for case, env, expected in rows:
            with self.subTest(case=case):
                self.assertIs(kinds_by_name(env), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
