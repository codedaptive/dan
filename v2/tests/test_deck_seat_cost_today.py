# codechi:test rit
"""Tests for collect/seat_cost_today.py: today's seat cost from a growing status-line log."""
from dan.testing.deck import fake_deck
import json
from dan.testing import scheduler as loop
import unittest

from dan.testing.deck import HOUR, MIN, NOW
from deck_support import metrics_row
from dan.deck.collect._read_new import TAIL
from dan.deck.collect.seat_cost_today import seat_cost_today


class IncrementalReadTests(unittest.TestCase):
    """seat_cost_today follows a growing status-line log, over one Cache shared by every read of a test."""

    def setUp(self):
        from dan.deck.collect import snapshot as collect
        self.cache = collect.Cache()
        self.root = loop.root
        self.ports = fake_deck()

    def test_seat_cost_today_counts_todays_sessions_inside_the_worktree_root_and_later_records(self):
        root = self.root / "wt-tessa"
        log = self.root / "wt-tessa.jsonl"
        rows = [
            metrics_row("s-in", NOW - 6 * HOUR, 1.0, root / "sub"),
            metrics_row("s-in", NOW - HOUR, 2.5, root / "sub"),
            metrics_row("s-yesterday", NOW - 17 * HOUR, 5.0, root),
            metrics_row("s-outside", NOW - 2 * HOUR, 7.0, root.parent / (root.name + "2")),
        ]
        loop.files.write_text(log, "".join(json.dumps(row) + "\n" for row in rows))
        self.assertEqual(seat_cost_today(self.ports, log, NOW, self.cache, root=str(root)), 2.5)
        self.assertEqual(seat_cost_today(self.ports, log, NOW, self.cache), 9.5)
        loop.files.append(log, json.dumps(metrics_row("s-new", NOW - 30 * MIN, 0.5, root)) + "\n")
        self.assertEqual(seat_cost_today(self.ports, log, NOW, self.cache, root=str(root)), 3.0)

    def test_seat_cost_today_is_a_lower_bound_when_the_log_was_first_read_from_mid_file(self):
        root = self.root / "wt-tessa"
        big = self.root / "big.jsonl"
        cut = metrics_row("old", NOW - 17 * HOUR, 1.0, root, pad=TAIL)
        recent = metrics_row("s-in", NOW - HOUR, 4.0, root / "sub")
        loop.files.write_text(big, json.dumps(cut) + "\n" + json.dumps(recent) + "\n")
        small = self.root / "small.jsonl"
        loop.files.write_text(small, json.dumps(metrics_row("s-in", NOW - HOUR, 1.0, root / "sub")) + "\n")
        self.assertEqual(seat_cost_today(self.ports, big, NOW, self.cache, root=str(root)), 4.0)
        self.assertTrue(self.cache.follow[("metrics", str(big))]["partial"])
        self.assertEqual(seat_cost_today(self.ports, small, NOW, self.cache, root=str(root)), 1.0)
        self.assertFalse(self.cache.follow[("metrics", str(small))]["partial"])
