"""up_start (work order up-stagger): up starts each session through the stagger it shares with the loop (start_held),
waiting while another session's start is under START_STAGGER_S old and has not shown its first turn. Unit tests: a fake clock, sleep and runtime; the runtime
replays scripted herdr observations, one per poll, and keeps a fake state file."""
import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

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

@pytest.mark.parametrize("views, halted_before, st, sleeps, observations, log_count", [
    pytest.param([IDLE_A], False, {"a": {"starting_at": T0, "first_turn_seen": False,
                                       "start_completion": 5, "start_term": "t1"}}, [1], None, None,
                 id="halt-during-wait"),
    pytest.param([], True, {}, [], None, 1, id="halt-before"),
    pytest.param([{**TURNED_A, "b": ("idle", None, 1, 0, "t2")}], False,
                 {"a": {"starting_at": T0, "first_turn_seen": False, "start_completion": 5, "start_term": "t1"}},
                 None, 1, 2, id="halt-before-present"),
])
def test_up_start_halted(views, halted_before, st, sleeps, observations, log_count):
    clock = Clock()
    rt = FakeRuntime(clock, views=views)
    rt.team.halted = lambda: halted_before or clock.t > T0
    assert not up_start(rt, "ws-1", session("b"), st, False, now=clock.now, sleep=clock.sleep)
    assert rt.starts == []
    if sleeps is not None:
        assert clock.sleeps == sleeps
    if observations is not None:
        assert rt.observes == observations
    if log_count is not None:
        assert len(rt.logs) == log_count
    halt_logs = [line for line in rt.logs if "HALTED" in line]
    assert len(halt_logs) == 1
    assert "Coord-b" in halt_logs[0]
    if log_count == 2:
        assert "HALTED" in rt.logs[1]
        assert "Coord-b" in rt.logs[1]


@pytest.mark.parametrize("second_view, disk_at, starts, sleeps", [
    pytest.param({"a": ("absent", None, None), "c": ("idle", None, 2, 1, "t3")}, {},
                 [("b", False, 1002.0, 2)], [1, 1], id="seen-turn-survives-reload"),
    pytest.param({"a": ("idle", None, 1, 0, "t1"), "c": ("idle", None, 2, 1, "t3")},
                 {2: {"a": {"starting_at": 1001.5, "first_turn_seen": False, "start_completion": 0,
                             "start_term": "t1"}}}, [("b", False, 1032.0, 32)], None, id="restart-not-seen"),
])
def test_up_start_reloaded_holders(second_view, disk_at, starts, sleeps):
    clock = Clock()
    rt = FakeRuntime(clock, views=[UpStartTests.POLL_1, second_view], disk_at=disk_at)
    rt.disk = copy.deepcopy(UpStartTests.HOLDERS)
    st = copy.deepcopy(UpStartTests.HOLDERS)
    up(rt, clock, st, ["b"])
    assert rt.starts == starts
    if sleeps is not None:
        assert clock.sleeps == sleeps


@pytest.mark.parametrize("state, resume, start_result, expected_result, starts, check_no_wait", [
    pytest.param({"b": {"sid": "s-old"}}, False, True, [True], [("b", False, 1000.0, 0)], True, id="no-holder"),
    pytest.param({}, True, False, [False], [("b", True, 1000.0, 0)], False, id="resume-refused"),
])
def test_up_start_immediate(state, resume, start_result, expected_result, starts, check_no_wait):
    clock = Clock()
    rt = FakeRuntime(clock, result=start_result)
    assert up(rt, clock, state, ["b"], resume=resume) == expected_result
    assert rt.starts == starts
    if check_no_wait:
        assert clock.sleeps == []
        assert rt.observes == 0
        assert rt.loads == 0


@pytest.mark.parametrize("views, result, starts, observations, check_wait, check_present", [
    pytest.param([IDLE_A, TURNED_A], [True, True], [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)],
                 None, True, False, id="wait-first-turn"),
    pytest.param([{**IDLE_A, "b": ("absent", None, None)}, {**TURNED_A, "b": ("idle", None, 1, 0, "t2")}],
                 [True, False], [("a", False, 1000.0, 0)], 2, False, True, id="already-present"),
    pytest.param([{**TURNED_A, "b": ("absent", None, None)}], [True, True],
                 [("a", False, 1000.0, 0), ("b", False, 1001.0, 1)], 1, False, False, id="absent"),
    pytest.param([IDLE_A, TURNED_A], [True, True], [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)],
                 2, False, False, id="omitted"),
])
def test_up_start_after_observation(views, result, starts, observations, check_wait, check_present):
    clock = Clock()
    rt = FakeRuntime(clock, views=views)
    assert up(rt, clock, {}, ["a", "b"]) == result
    assert rt.starts == starts
    if observations is not None:
        assert rt.observes == observations
    if check_wait:
        assert clock.sleeps == [1, 1]
        assert len(rt.logs) == 1
        assert rt.logs[0].split()[1:6:2] == ["Coord-b", "a", "0s"]
    if check_present:
        assert len(rt.logs) == 2
        assert "Coord-b" in rt.logs[1]
        assert "idle" in rt.logs[1]


@pytest.mark.parametrize("view, check_sleep", [
    pytest.param({"a": ("idle", None, 1, 1, "t9")}, False, id="new-terminal-turn"),
    pytest.param({"a": ("working", None, 1, 5, "t1")}, True, id="working"),
    pytest.param({"a": ("blocked", None, 1, 5, "t1")}, False, id="blocked"),
])
def test_up_start_releases_hold(view, check_sleep):
    clock = Clock()
    rt = FakeRuntime(clock, views=[view])
    up(rt, clock, {}, ["a", "b"])
    assert rt.starts[1] == ("b", False, 1001.0, 1)
    if check_sleep:
        assert clock.sleeps == [1]


if __name__ == "__main__":
    unittest.main()
