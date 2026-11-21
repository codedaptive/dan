"""At a fixed height, ALERTS shows six alerts and counts the rest."""
import unittest

from deck_support import NOW, RenderCase


class RenderAlertsTests(RenderCase):
    """The ALERTS box limits rows at a fixed height."""

    def log(self, n):
        return [{"key": f"over_cap:t{i}:cap", "kind": "over_cap", "team": f"t{i}", "session": None,
                 "text": f"alert number {i}", "since": NOW - i} for i in range(n)]

    def test_alerts_limit_at_fixed_height(self):
        box = self.box(self.rows(alert_log=self.log(9), height=40), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in box), 6)
        self.assertIn("+3 more", box[0][1])
        whole = self.box(self.rows(alert_log=self.log(9)), "ALERTS")
        self.assertEqual(sum("▲" in t for _, t, _ in whole), 9)


if __name__ == "__main__":
    unittest.main()
