"""cmd_up's starts (work order up-stagger): up starts its staff one at a time, each waiting for the one before to show
its first turn or for START_STAGGER_S, and resumes per start_resumes with --resume standing in for the manifest's
resume. Unit tests: a fake team, runtime, clock and sleep; the log goes to an in-memory sink."""
import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402

T0 = 1000.0


class Clock:
    def __init__(self):
        self.t = T0
        self.sleeps = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


class Sink:
    def __init__(self, lines):
        self.lines = lines

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write(self, text):
        self.lines.append(text)


class FakePath:
    def __init__(self, sink):
        self.sink = sink

    def __truediv__(self, name):
        return self

    def exists(self):
        return False

    def write_text(self, text):
        pass

    def unlink(self, missing_ok=False):
        pass

    def open(self, mode):
        return Sink(self.sink)


class FakeTeam:
    def __init__(self, keys, state):
        self.dir = FakePath([])
        self.product = "demo"
        self.herdr_session = "demo"
        self.t = SimpleNamespace(home=self.dir, manifest="demo.toml")
        self.disk = state
        self._sessions = [SimpleNamespace(key=k, display=f"Coord-{k}", kind="staff") for k in keys]

    def render_roles(self):
        pass

    def approve_dirs(self):
        return 0

    def halted(self):
        return False

    def held(self, key):
        return False

    def sessions(self):
        return self._sessions

    def session(self, name):
        return next((s for s in self._sessions if s.key == name), None)

    def load_state(self):
        return copy.deepcopy(self.disk)


class FakeRuntime:
    """observe() returns views[i] on its i-th call (the last one repeats); cmd_up makes the first call itself."""

    def __init__(self, team, clock, views):
        self.team = team
        self.clock = clock
        self.views = views
        self.observes = 0
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.herdr = SimpleNamespace(ensure_server=lambda path: False)

    def workspace(self):
        return "ws-1"

    def observe(self, ws):
        self.observes += 1
        return self.views[min(self.observes, len(self.views)) - 1]

    def start(self, s, st, resume=False):
        self.starts.append((s.key, resume, self.clock.t, self.observes))
        rec = {"starting_at": self.clock.t, "first_turn_seen": False, "start_completion": 0, "start_term": "t1"}
        st.setdefault(s.key, {}).update(rec)
        self.team.disk.setdefault(s.key, {}).update(rec)
        return True


ABSENT = {"a": ("absent", None, None), "b": ("absent", None, None)}
A_NO_TURN = {"a": ("idle", None, 1, 0, "t1"), "b": ("absent", None, None)}
A_TURNED = {"a": ("idle", None, 2, 1, "t1"), "b": ("absent", None, None)}


def up(views, state=None, resume=False, halt_after_first_sleep=False):
    clock = Clock()
    team = FakeTeam(["a", "b"], state or {})
    if halt_after_first_sleep:
        team.halted = lambda: clock.t > T0
    rt = FakeRuntime(team, clock, views)
    args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=resume, no_loop=True)
    with mock.patch("codeteam2.scheduler.ts", clock.now), mock.patch("codeteam2.up_start.time.sleep", clock.sleep), \
            mock.patch("builtins.print"):
        cli.cmd_up(team, rt, args)
    return rt, clock


class CmdUpStaggerTests(unittest.TestCase):
    def test_team_halted_during_wait_does_not_start_b(self):
        rt, clock = up([ABSENT, A_NO_TURN], halt_after_first_sleep=True)
        self.assertEqual(rt.starts, [("a", False, 1000.0, 1)])
        self.assertEqual(clock.sleeps, [1])

    def test_b_starts_after_a_shows_its_first_turn(self):
        rt, clock = up([ABSENT, A_NO_TURN, A_TURNED])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 1), ("b", False, 1002.0, 3)])
        self.assertEqual(clock.sleeps, [1, 1])
        self.assertIn("start Coord-b waits: a started 0s ago and has not shown its first turn", rt.logs)

    def test_b_starts_thirty_seconds_after_a_that_never_turns(self):
        rt, clock = up([ABSENT, A_NO_TURN])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 1), ("b", False, 1030.0, 31)])
        self.assertEqual(len(clock.sleeps), 30)

    def test_agents_resume_resumes_without_the_resume_flag(self):
        state = {"a": {"sid": "s-a", "agents_resume": True}, "b": {"sid": "s-b"}}
        rt, _ = up([ABSENT, A_TURNED], state=state)
        self.assertEqual([(k, r) for k, r, _, _ in rt.starts], [("a", True), ("b", False)])

    def test_the_resume_flag_resumes_a_recorded_conversation(self):
        state = {"a": {"sid": "s-a"}}
        rt, _ = up([ABSENT, A_TURNED], state=state, resume=True)
        self.assertEqual([(k, r) for k, r, _, _ in rt.starts], [("a", True), ("b", False)])


if __name__ == "__main__":
    unittest.main()
