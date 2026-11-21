"""Tests for render/_mail_counts.py: a snapshot without broadcast fields shows no ring.
"""
import unittest

from deck_support import BUDGET_WIDTHS, RenderCase


class RenderBroadcastTests(RenderCase):
    """deck-fixes item 6, render half: undelivered broadcasts show as `◎n` apart from mail (broadcast_cases)."""

    def test_a_snapshot_without_broadcast_fields_shows_no_ring(self):
        for width in sorted({30, 80, 120, 180, *BUDGET_WIDTHS}):
            for cursor in range(4):
                with self.subTest(width=width, cursor=cursor):
                    screen = self.screen(width=width, cursor=cursor)
                    self.assertNotIn("◎", screen)


if __name__ == "__main__":
    unittest.main()
