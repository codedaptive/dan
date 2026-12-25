# codechi:test zit
"""Zone check probes and hang settings."""
import unittest
from dan.landing.queue import plan
from dan.landing.comment_only import entries


class Checks(unittest.TestCase):
    def test_make_has_check(self):
        for row_id, code, output, expected in [
            ("success", 0, "", True),
            ("no_rule", 2, "make: No rule to make target 'check'.", False),
            ("broken_is_still_a_check", 2, "syntax error", True),
        ]:
            with self.subTest(row=row_id):
                self.assertIs(plan.make_has_check(code, output), expected)
                print(f"PASS {row_id}")

    def test_has_zone_check_manifest_or_make(self):
        self.assertEqual([plan.has_zone_check("", False), plan.has_zone_check("/pc", False),
                          plan.has_zone_check("", True)], [False, True, True])


def test_hang_examples():
    assert entries.hang_settings({}) == {"CODETEAM_HANG_WINDOW": "600", "CODETEAM_HANG_CPU_PCT": "1"}
    assert entries.hang_settings({"hang_min": 7, "hang_cpu_pct": 3}) == {"CODETEAM_HANG_WINDOW": "420", "CODETEAM_HANG_CPU_PCT": "3"}
    assert entries.hang_settings({"hang_min": 0.5}) == {"CODETEAM_HANG_WINDOW": "30", "CODETEAM_HANG_CPU_PCT": "1"}
    assert entries.hang_settings({"hang_min": 2.5, "hang_cpu_pct": 0.5}) == {"CODETEAM_HANG_WINDOW": "150", "CODETEAM_HANG_CPU_PCT": "0.5"}
