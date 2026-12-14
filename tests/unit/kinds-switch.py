#!/usr/bin/env python3
"""Manifest switch accepts only a stripped representation of one."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
from dan.testsel.kinds import kinds_by_name, probe_args, selected_by_kind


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

    def test_named_and_unnamed_selection(self):
        for requested, group, present, expected in [
            ("unit", None, False, True), ("unit", "integration", True, False),
            ("integration", None, True, False), ("integration", None, False, True),
            ("validation", "validation", True, True), ("validation", "unit", False, False),
        ]:
            with self.subTest(requested=requested, group=group, present=present):
                self.assertIs(selected_by_kind(requested, group, "test", {"test"} if present else set()), expected)

    def test_probe_preserves_user_options_only(self):
        args = ("-p", "no:cacheprovider", "--codeteam-kind=unit", "-p", "dan.program.kinds",
                "--codeteam-kind-probe", "/probe", "-p", "custom", "--codeteam-kind", "integration",
                "--codeteam-kind-probe=/probe", "-k", "some", "tests")
        self.assertEqual(probe_args(args), ["-p", "custom", "-k", "some", "tests"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
