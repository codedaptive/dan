# codechi:test rit
"""codeteam v2 unit tests: the message store's pure helpers (real_mail)."""
import unittest

from dan.policy.real_mail import real_mail


class StoreTests(unittest.TestCase):
    def test_real_mail(self):
        cases = [
            ("empty", [], []),
            ("all real", [{"id": 1, "ride": 0}, {"id": 2, "ride": False}],
             [{"id": 1, "ride": 0}, {"id": 2, "ride": False}]),
            ("all ride", [{"id": 1, "ride": 1}, {"id": 2, "ride": 1}], []),
            ("mixed", [{"id": 1, "ride": 0}, {"id": 2, "ride": 1},
                       {"id": 3, "ride": None}, {"id": 4, "ride": 1}],
             [{"id": 1, "ride": 0}, {"id": 3, "ride": None}]),
        ]
        for name, rows, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(real_mail(rows), expected)
