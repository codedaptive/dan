"""own_since: the ref from which a work order's own commits are counted."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.own_since import own_since  # noqa: E402


class OwnSinceTests(unittest.TestCase):
    def test_v55_bookmark_takes_precedence_over_base(self):
        self.assertEqual(own_since({"v55": True, "bookmark": "zone/custom", "base": "abc"}, "eventlog"),
                         "zone/custom")

    def test_v55_missing_bookmark_uses_zone(self):
        self.assertEqual(own_since({"v55": True}, "eventlog"), "zone/eventlog")

    def test_v55_empty_bookmark_uses_zone(self):
        self.assertEqual(own_since({"v55": True, "bookmark": ""}, "eventlog"), "zone/eventlog")

    def test_string_true_uses_base(self):
        self.assertEqual(own_since({"v55": "true", "bookmark": "zone/custom", "base": "base-commit"}, "eventlog"),
                         "base-commit")

    def test_integer_one_uses_base(self):
        self.assertEqual(own_since({"v55": 1, "bookmark": "zone/custom", "base": "base-commit"}, "eventlog"),
                         "base-commit")

    def test_missing_v55_uses_base(self):
        self.assertEqual(own_since({"base": "abc"}, "eventlog"), "abc")

    def test_missing_v55_and_base_returns_empty(self):
        self.assertEqual(own_since({}, "eventlog"), "")

    def test_none_base_returns_empty(self):
        self.assertEqual(own_since({"base": None}, "eventlog"), "")


if __name__ == "__main__":
    unittest.main()
