"""up_start (work order up-stagger): up starts each session through the stagger it shares with the loop (start_held),
waiting while another session's start is under START_STAGGER_S old and has not shown its first turn. Unit tests: a fake clock, sleep and runtime; the runtime
replays scripted herdr observations, one per poll, and keeps a fake state file."""
import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.up_start import up_start  # noqa: E402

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


class FakeRuntime:
    """observe() returns views[i] on its i-th call (the last one repeats); load_state() returns a copy of the state
    file, to which disk_at[n] is added on its n-th call (a start made by a running loop)."""

    def __init__(self, clock, views=(), disk_at=None, result=True):
        self.clock = clock
        self.views = list(views)
        self.disk = {}
        self.disk_at = disk_at or {}
        self.loads = 0
        self.observes = 0
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.result = result
        self.team = SimpleNamespace(load_state=self.load_state, halted=lambda: False)

    def load_state(self):
        self.loads += 1
        self.disk.update(copy.deepcopy(self.disk_at.get(self.loads, {})))
        return copy.deepcopy(self.disk)

    def observe(self, ws):
        assert ws == "ws-1"
        self.observes += 1
        return self.views[min(self.observes, len(self.views)) - 1] if self.views else {}

    def start(self, s, st, resume=False):
        self.starts.append((s.key, resume, self.clock.t, self.observes))
        rec = {"starting_at": self.clock.t, "first_turn_seen": False, "start_completion": 5, "start_term": "t1"}
        st.setdefault(s.key, {}).update(rec)
        self.disk.setdefault(s.key, {}).update(rec)
        return self.result


def session(key):
    return SimpleNamespace(key=key, display=f"Coord-{key}")


def up(rt, clock, st, keys, resume=False):
    return [up_start(rt, "ws-1", session(k), st, resume, now=clock.now, sleep=clock.sleep) for k in keys]


IDLE_A = {"a": ("idle", None, 1, 5, "t1")}            # a's terminal still at its start count: no turn yet
TURNED_A = {"a": ("idle", None, 2, 6, "t1")}          # one turn completed on the same terminal


class UpStartTests(unittest.TestCase):
    def test_halt_during_wait_stops_without_starting(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[IDLE_A])
        rt.team.halted = lambda: clock.t > T0
        st = {"a": {"starting_at": T0, "first_turn_seen": False, "start_completion": 5, "start_term": "t1"}}

        self.assertFalse(up_start(rt, "ws-1", session("b"), st, False, now=clock.now, sleep=clock.sleep))
        self.assertEqual(rt.starts, [])
        self.assertEqual(clock.sleeps, [1])
        halt_logs = [line for line in rt.logs if "HALTED" in line]
        self.assertEqual(len(halt_logs), 1)
        self.assertIn("Coord-b", halt_logs[0])

    def test_halted_before_call_stops_without_waiting_or_starting(self):
        clock = Clock()
        rt = FakeRuntime(clock)
        rt.team.halted = lambda: True

        self.assertFalse(up_start(rt, "ws-1", session("b"), {}, False, now=clock.now, sleep=clock.sleep))
        self.assertEqual(rt.starts, [])
        self.assertEqual(clock.sleeps, [])
        self.assertEqual(len(rt.logs), 1)
        self.assertIn("HALTED", rt.logs[0])
        self.assertIn("Coord-b", rt.logs[0])

    def test_no_holder_starts_at_once(self):
        clock = Clock()
        rt = FakeRuntime(clock)
        self.assertEqual(up(rt, clock, {"b": {"sid": "s-old"}}, ["b"]), [True])
        self.assertEqual(rt.starts, [("b", False, 1000.0, 0)])
        self.assertEqual(clock.sleeps, [])
        self.assertEqual(rt.observes, 0)
        self.assertEqual(rt.loads, 0)

    def test_resume_and_the_start_s_result_pass_through(self):
        clock = Clock()
        rt = FakeRuntime(clock, result=False)
        self.assertEqual(up(rt, clock, {}, ["b"], resume=True), [False])
        self.assertEqual(rt.starts, [("b", True, 1000.0, 0)])

    def test_second_start_waits_for_the_first_s_turn(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[IDLE_A, TURNED_A])
        self.assertEqual(up(rt, clock, {}, ["a", "b"]), [True, True])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)])
        self.assertEqual(clock.sleeps, [1, 1])
        self.assertEqual(rt.logs, ["start Coord-b waits: a started 0s ago and has not shown its first turn"])

    def test_waiting_start_is_skipped_when_last_observation_shows_session_present(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[
            {**IDLE_A, "b": ("absent", None, None)},
            {**TURNED_A, "b": ("idle", None, 1, 0, "t2")},
        ])

        self.assertEqual(up(rt, clock, {}, ["a", "b"]), [True, False])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 0)])
        self.assertEqual(rt.observes, 2)
        self.assertEqual(len(rt.logs), 2)
        self.assertIn("Coord-b", rt.logs[1])
        self.assertIn("already running", rt.logs[1])
        self.assertIn("idle", rt.logs[1])

    def test_waiting_start_proceeds_when_last_observation_says_absent(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[{**TURNED_A, "b": ("absent", None, None)}])

        self.assertEqual(up(rt, clock, {}, ["a", "b"]), [True, True])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 0), ("b", False, 1001.0, 1)])
        self.assertEqual(rt.observes, 1)

    def test_waiting_start_proceeds_when_last_observation_omits_the_session(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[IDLE_A, TURNED_A])

        self.assertEqual(up(rt, clock, {}, ["a", "b"]), [True, True])
        self.assertEqual(rt.starts, [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)])
        self.assertEqual(rt.observes, 2)
        self.assertFalse(any("already running" in line for line in rt.logs))

    def test_halt_wins_when_waiting_session_is_already_present(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[{**TURNED_A, "b": ("idle", None, 1, 0, "t2")}])
        rt.team.halted = lambda: clock.t > T0
        st = {"a": {"starting_at": T0, "first_turn_seen": False, "start_completion": 5, "start_term": "t1"}}

        self.assertFalse(up_start(rt, "ws-1", session("b"), st, False, now=clock.now, sleep=clock.sleep))
        self.assertEqual(rt.starts, [])
        self.assertEqual(rt.observes, 1)
        self.assertEqual(len(rt.logs), 2)
        self.assertIn("Coord-b", rt.logs[1])
        self.assertIn("HALTED", rt.logs[1])

    def test_a_turn_on_a_new_terminal_counts_from_zero(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[{"a": ("idle", None, 1, 1, "t9")}])
        up(rt, clock, {}, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1001.0, 1))

    def test_working_status_releases_the_hold(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[{"a": ("working", None, 1, 5, "t1")}])
        up(rt, clock, {}, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1001.0, 1))
        self.assertEqual(clock.sleeps, [1])

    def test_blocked_status_releases_the_hold(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[{"a": ("blocked", None, 1, 5, "t1")}])
        up(rt, clock, {}, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1001.0, 1))

    def test_a_start_that_never_turns_holds_for_thirty_seconds(self):
        clock = Clock()
        rt = FakeRuntime(clock, views=[IDLE_A])
        up(rt, clock, {}, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1030.0, 30))
        self.assertEqual(len(clock.sleeps), 30)
        self.assertEqual(len(rt.logs), 1)

    def test_a_loop_s_start_seen_in_the_state_file_holds(self):
        clock = Clock()
        loop_c = {"c": {"starting_at": 1001.0, "first_turn_seen": False, "start_completion": 0, "start_term": "t3"}}
        c_idle = {"c": ("idle", None, 1, 0, "t3")}
        views = [{**TURNED_A, **c_idle}, {**TURNED_A, **c_idle}, {**TURNED_A, "c": ("idle", None, 2, 1, "t3")}]
        rt = FakeRuntime(clock, views=views, disk_at={1: loop_c})
        st = {}
        up(rt, clock, st, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1003.0, 3))
        self.assertEqual(clock.sleeps, [1, 1, 1])
        self.assertEqual(st["c"]["starting_at"], 1001.0)

    # a and c hold b. Poll 1 shows a working while c still holds; poll 2 reloads a's record without the mark and shows
    # a gone, while c turns.
    HOLDERS = {"a": {"starting_at": 990.0, "first_turn_seen": False, "start_completion": 5, "start_term": "t1"},
               "c": {"starting_at": 995.0, "first_turn_seen": False, "start_completion": 0, "start_term": "t3"}}
    POLL_1 = {"a": ("working", None, 1, 5, "t1"), "c": ("idle", None, 1, 0, "t3")}

    def holders(self, clock, views, disk_at=None):
        rt = FakeRuntime(clock, views=views, disk_at=disk_at)
        rt.disk = copy.deepcopy(self.HOLDERS)
        return rt, copy.deepcopy(self.HOLDERS)

    def test_a_seen_first_turn_outlasts_the_reload(self):
        clock = Clock()
        rt, st = self.holders(clock, [self.POLL_1, {"a": ("absent", None, None), "c": ("idle", None, 2, 1, "t3")}])
        up(rt, clock, st, ["b"])
        self.assertEqual(rt.starts, [("b", False, 1002.0, 2)])
        self.assertEqual(clock.sleeps, [1, 1])

    def test_a_restart_does_not_inherit_the_first_turn(self):
        clock = Clock()
        restart_a = {"a": {"starting_at": 1001.5, "first_turn_seen": False, "start_completion": 0, "start_term": "t1"}}
        views = [self.POLL_1, {"a": ("idle", None, 1, 0, "t1"), "c": ("idle", None, 2, 1, "t3")}]
        rt, st = self.holders(clock, views, disk_at={2: restart_a})
        up(rt, clock, st, ["b"])
        self.assertEqual(rt.starts, [("b", False, 1032.0, 32)])


if __name__ == "__main__":
    unittest.main()
