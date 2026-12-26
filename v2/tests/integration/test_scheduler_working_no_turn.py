# codechi:test zit
import unittest
from unittest.mock import patch

from dan.testing import scheduler as loop
from loop_support import ObservationFreshnessFixture


class StaleAwaitingTurnTests(ObservationFreshnessFixture, unittest.TestCase):
    def test_tick_alerts_once_per_stuck_delivery_episode(self):
        now = [2_000_000_000.0]
        with patch.object(loop.clock, "now", lambda: now[0]):
            mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "work")
            self.store.mark(mid, "delivered")
            waiting = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "waiting")
            st = self.team.load_state()
            st["a"].update(status="working", awaiting_turn=True, last_mids=[mid],
                           delivered_at=now[0] - 3600, first_turn_seen=True)
            self.team.save_state(st)
            self.herdr.status["a"] = "working"
            self.rt.tick()
            self.rt.tick()
            self.assertEqual(len(self.herdr.notifications), 1)
            notes = self.store.pending("orc")
            self.assertEqual(len(notes), 1)
            self.assertEqual(notes[0]["kind"], "NOTE")
            for text in (notes[0]["body"], self.herdr.notifications[0][1]):
                self.assertIn("working", text.lower())
                self.assertIn("turn", text.lower())
            self.assertEqual(self.store.get(mid)["state"], "delivered")
            self.assertEqual(self.store.get(waiting)["state"], "queued")
            self.assertEqual(self.herdr.prompts, [])
            self.assertEqual(self.herdr.typed, [])

            self.herdr.status["a"] = "idle"
            self.rt.tick()
            self.assertFalse(self.team.load_state()["a"]["alerted"])
            self.herdr.status["a"] = "working"
            self.rt.tick()
            st = self.team.load_state()
            st["a"]["alerted"] = True
            self.herdr.screen = "❯ "
            self.rt.deliver(self.team.session("a"), (waiting,), st)
            self.assertEqual(self.store.get(waiting)["state"], "delivered")
            self.assertFalse(st["a"]["alerted"])
            self.team.save_state(st)
            now[0] += 180
            self.rt.tick()
            self.rt.tick()
            self.assertEqual(len(self.herdr.notifications), 2)
            self.assertEqual(len(self.store.pending("orc")), 2)
