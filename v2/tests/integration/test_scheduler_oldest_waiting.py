# codechi:test zit
"""The real loop tick delivers to the sessions whose mail has waited longest."""
import unittest

from loop_support import ObservationFreshnessFixture


class OldestWaitingTests(ObservationFreshnessFixture, unittest.TestCase):
    def test_tick_oldest_waiting_sessions_are_not_starved(self):
        from types import SimpleNamespace
        from loop_support import seed_owned

        self.team._sessions.append(SimpleNamespace(key="c", display="Coord-c", kind="lane", agent="c", cwd=self.team.dir))
        self.herdr.status["c"] = "idle"
        self.herdr.pids["c"] = 4200
        seed_owned(self.herdr, self.team)
        self.track_actions()
        for key in ("b", "c"):
            self.store.add("general", "Orc", "REQUEST", f"Coord-{key}", key, "waiting")
        for tick in range(3):
            self.store.clock.wall_ns += 1_000_000_000
            self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "fresh")
            self.herdr.seqs["a"] = tick + 1
            self.rt.tick()
        self.assertTrue({"b", "c"}.issubset({key for key, _ in self.herdr.prompts}))
