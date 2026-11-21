"""Tests for render/_pinned.py: at a fixed height ALERTS shows at most ALERT_ROWS and counts the rest.
"""
import unittest

from deck_support import NOW, RenderCase
from codeteam2.deck.render._pinned import ALERT_ROWS


class RenderAlertsTests(RenderCase):
    """The ALERTS box: newest first, red kinds salmon, at most ALERT_ROWS with a height."""

    def log(self, n):
        return [{"key": f"over_cap:t{i}:cap", "kind": "over_cap", "team": f"t{i}", "session": None,
                 "text": f"alert number {i}", "since": NOW - i} for i in range(n)]

    def test_with_a_height_at_most_alert_rows_and_the_rest_counted(self):
        box = self.box(self.rows(alert_log=self.log(9), height=40), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in box), ALERT_ROWS)
        self.assertIn("+3 more", box[0][1])
        whole = self.box(self.rows(alert_log=self.log(9)), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in whole), 9)


if __name__ == "__main__":
    unittest.main()
