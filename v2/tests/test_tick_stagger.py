"""Runtime.tick's starts (work order start-agent-check): one start at a time until its first turn shows or
START_STAGGER_S passes; a start resumes per start_resumes; check_agents runs once per tick while the team is up.
Unit tests: the real tick over test_v2's in-memory fakes (team, herdr, store), a settable clock, and Runtime.start
replaced by a recorder (cli up's direct start is not under test here)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from codeteam2 import scheduler  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from test_v2 import FakeHerdr, FakePath, FakeStore, FakeTeam  # noqa: E402

T0 = 2_000_000_000.0


class TickStartTests(unittest.TestCase):
    def setUp(self):
        self.clock = T0
        for target, name in ((scheduler, "ts"), (scheduler.time, "monotonic")):
            p = patch.object(target, name, lambda: self.clock)
            p.start()
            self.addCleanup(p.stop)
        self.starts = []

    def make(self, keys, state=None, cfg=None, mail=True):
        self.team = FakeTeam("/fake-team", keys)
        self.team.dir = FakePath()
        self.team.state = state or {}
        self.team.cfg = cfg or {}
        self.herdr = FakeHerdr({k: "absent" for k in keys})
        self.store = FakeStore()
        self.logs = []
        self.rt = Runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"
        self.rt.manifest_mtime = lambda: None
        self.rt.transcript = lambda rec: None

        def start(s, st, resume=False):
            self.starts.append((s.key, resume))
            st.setdefault(s.key, {}).update({"starting_at": self.clock, "first_turn_seen": False})
            return True
        self.rt.start = start
        for k in keys if mail else ():
            self.store.add("general", "Orc", "REQUEST", f"Coord-{k}", k, f"for {k}")

    # ---------------------------------------------------------------- the stagger
    def test_the_second_start_waits_for_the_first_turn(self):
        self.make(["a", "b"])
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False)])
        self.clock = T0 + 5
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False)])
        self.herdr.status["a"] = "working"                  # a's first turn shows
        self.clock = T0 + 10
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False), ("b", False)])

    def test_the_second_start_waits_at_most_the_stagger(self):
        self.make(["a", "b"])
        self.rt.tick()
        self.clock = T0 + 29
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False)])
        self.clock = T0 + 30
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False), ("b", False)])

    # ---------------------------------------------------------------- resume
    def test_a_start_asked_to_resume_by_the_agent_check_resumes(self):
        self.make(["a"], state={"a": {"sid": "s-old", "agents_resume": True}})
        self.rt.tick()
        self.assertEqual(self.starts, [("a", True)])

    def test_a_recorded_conversation_alone_does_not_resume(self):
        self.make(["a"], state={"a": {"sid": "s-old"}}, cfg={"resume": False})
        self.rt.tick()
        self.assertEqual(self.starts, [("a", False)])

    def test_the_team_s_resume_setting_resumes(self):
        self.make(["a"], state={"a": {"sid": "s-old"}}, cfg={"resume": True})
        self.rt.tick()
        self.assertEqual(self.starts, [("a", True)])

    # ---------------------------------------------------------------- the agent check
    def test_the_agent_check_runs_once_per_tick(self):
        self.make(["a", "b"], mail=False)
        self.herdr.status.update({"a": "idle", "b": "working"})
        with patch.object(scheduler, "check_agents") as check:
            self.rt.tick()
        self.assertEqual(check.call_count, 1)
        rt, sessions, status, st, now, held = check.call_args.args
        self.assertIs(rt, self.rt)
        self.assertEqual(sorted(sessions), ["a", "b"])
        self.assertEqual(status, {"a": "idle", "b": "working"})
        self.assertIs(st, self.team.state)
        self.assertEqual(now, T0)
        self.assertEqual(held, set())

    def test_no_agent_check_while_the_team_is_halted(self):
        self.make(["a"], mail=False)
        self.herdr.status["a"] = "idle"
        self.team.halted = lambda: True
        with patch.object(scheduler, "check_agents") as check:
            self.rt.tick()
        self.assertEqual(check.call_count, 0)


if __name__ == "__main__":
    unittest.main()
