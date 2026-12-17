# codechi:test rit
import unittest

from dan.deck.collect.read_lock_holder import read_lock_holder


class ReadLockHolderTests(unittest.TestCase):
    def test_read_lock_holder(self):
        rows = [
            ("holder line", '{"pid": 6001, "command": "codeteam-land t.toml join wo-b", "since": 123}\n',
             {6001}, {"pid": 6001, "command": "codeteam-land t.toml join wo-b"}),
            ("empty", "", set(), None),
            ("bad JSON", "{bad", set(), None),
            ("too deep", "[" * 100000, set(), None),
            ("non-dict", "[]", set(), None),
            ("missing pid", '{"command": "join"}', {6001}, None),
            ("missing command", '{"pid": 6001}', {6001}, None),
            ("boolean pid", '{"pid": true, "command": "join"}', {1}, None),
            ("dead pid", '{"pid": 6001, "command": "join"}', set(), None),
        ]
        for name, text, alive, expected in rows:
            with self.subTest(name=name):
                self.assertEqual(read_lock_holder(text, alive), expected)
