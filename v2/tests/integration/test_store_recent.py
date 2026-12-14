"""The legacy CLI mailbox against SQLite."""
import unittest

from conftest import integration_module, real_store

pytestmark = integration_module


class StoreRecentTests(unittest.TestCase):
    def test_recent_matches_unicode_sender_case(self):
        cases = [  # (stored sender, stored target, query target, expected ids)
            ("coord-équipe", "other", "Coord-Équipe", [1]),
            ("Orc", "coord-équipe", "Coord-Équipe", []),
            ("Orc", "other", "OTHER", []),
        ]
        for sender, stored, target, expected in cases:
            with self.subTest(sender=sender, stored=stored, target=target):
                with real_store() as store:
                    store.add("general", sender, "NOTE", stored, stored, "message")
                    self.assertEqual([row["id"] for row in store.recent(target=target, limit=20)], expected)
