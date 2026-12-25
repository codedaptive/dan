# codechi:test rit
"""Runtime.tick's starts (work order start-agent-check): one start at a time until its first turn shows or
START_STAGGER_S passes; a start resumes per start_resumes; check_agents runs once per tick while the team is up.
Unit tests: the real tick over shared in-memory fakes (team, herdr, store), a settable clock, and Runtime.start
replaced by a recorder (cli up's direct start is not under test here)."""
import unittest
from unittest.mock import patch

import pytest
from dan.scheduler import runtime_tick
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import FakeHerdr, FakeStore, FakeTeam, make_runtime  # noqa: E402

T0 = 2_000_000_000.0


class TickStartTests(unittest.TestCase):
    def setUp(self):
        self.clock = T0
        for target, name in ((loop.clock, "now"), (loop.clock, "monotonic")):
            p = patch.object(target, name, lambda: self.clock)
            p.start()
            self.addCleanup(p.stop)
        self.starts = []

    def make(self, keys, state=None, cfg=None, mail=True):
        self.team = FakeTeam("/fake-team", keys)
        self.team.state = state or {}
        self.team.cfg = cfg or {}
        self.herdr = FakeHerdr({k: "absent" for k in keys})
        self.store = FakeStore()
        self.logs = []
        self.rt = make_runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.manifest_mtime = lambda: None
        self.rt.transcript = lambda rec: None

        def start(s, st, resume=False):
            self.starts.append((s.key, resume))
            put_seat(self.rt, s, s.key)
            st[s.key].update({"starting_at": self.clock, "first_turn_seen": False})
            return True
        self.rt.start = start
        for k in keys if mail else ():
            self.store.add("general", "Orc", "REQUEST", f"Coord-{k}", k, f"for {k}")

    def seat(self, key, status):
        self.rt.terminals.report(put_seat(self.rt, self.team.session(key), key), status)

    # ---------------------------------------------------------------- the agent check
    def test_the_agent_check_runs_once_per_tick(self):
        self.make(["a", "b"], mail=False)
        self.seat("a", "idle")
        self.seat("b", "working")
        with patch.object(runtime_tick, "check_agents") as check:
            self.rt.tick()
        self.assertEqual(check.call_count, 1)
        files, turn, actions, sessions, status, st, now, held = check.call_args.args
        self.assertIs(actions.team, self.rt.team)
        self.assertIs(actions.store, self.rt.store)
        self.assertIs(actions.herdr, self.rt.herdr)
        self.assertIs(files, self.rt.files)
        self.assertEqual(turn, self.rt.ports.resume_turn())
        self.assertEqual(sorted(sessions), ["a", "b"])
        self.assertEqual(status, {"a": "idle", "b": "working"})
        self.assertIs(st, self.team.state)
        self.assertEqual(now, T0)
        self.assertEqual(held, set())

    def test_no_agent_check_while_the_team_is_halted(self):
        self.make(["a"], mail=False)
        self.seat("a", "idle")
        self.team.halted = lambda: True
        with patch.object(runtime_tick, "check_agents") as check:
            self.rt.tick()
        self.assertEqual(check.call_count, 0)


@pytest.fixture
def tick_case():
    case = TickStartTests("runTest")
    case.setUp()
    try:
        yield case
    finally:
        case.doCleanups()


@pytest.mark.parametrize("middle, end, working", [
    pytest.param(5, 10, True, id="first-turn"),
    pytest.param(29, 30, False, id="stagger-bound"),
])
def test_tick_staggers_starts(tick_case, middle, end, working):
    case = tick_case
    case.make(["a", "b"])
    case.rt.tick()
    if working:
        assert case.starts == [("a", False)]
    case.clock = T0 + middle
    case.rt.tick()
    assert case.starts == [("a", False)]
    if working:
        case.rt.terminals.report(case.team.state["a"]["address"], "working")
    case.clock = T0 + end
    case.rt.tick()
    assert case.starts == [("a", False), ("b", False)]


@pytest.mark.parametrize("state, cfg", [
    pytest.param({"a": {"sid": "s-old", "agents_resume": True}}, None, id="agents"),
    pytest.param({"a": {"sid": "s-old"}}, {"resume": True}, id="team"),
])
def test_tick_resumes(tick_case, state, cfg):
    tick_case.make(["a"], state=state, cfg=cfg)
    tick_case.rt.tick()
    assert tick_case.starts == [("a", True)]
