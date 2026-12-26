# codechi:test rit
"""Staggered starts with a scripted terminal list and concurrent changes to team state."""
import copy
import unittest
from functools import partial

import pytest
from dan.scheduler.listed_seats import listed_seats
from dan.scheduler.record_start import record_start
from dan.team.up_start import up_start
from dan.testing.stagger import A_NO_TURN as IDLE_A, A_TURNED as TURNED_A, Clock, FakeRuntime, FakeTeam

T0 = 1000.0


class _Team(FakeTeam):
    def __init__(self, disk_at):
        super().__init__(["a", "b", "c"], {})
        self.disk_at = disk_at or {}
        self.loads = 0

    def load_state(self):
        self.loads += 1
        self.disk.update(copy.deepcopy(self.disk_at.get(self.loads, {})))
        return super().load_state()


def _holder(address, at):
    rec = {"starting_at": at, "first_turn_seen": False}
    record_start(rec, address, at, "mail", None)
    return rec


def up(rt, clock, st, keys, resume=False):
    seats = partial(listed_seats, rt.terminals, rt.team)
    return [up_start(clock, rt, rt.team.session(k), st, resume, seats) for k in keys]


class UpStartTests(unittest.TestCase):
    def test_a_start_that_never_turns_holds_for_thirty_seconds(self):
        clock = Clock()
        rt = FakeRuntime(_Team(None), clock, [IDLE_A])
        up(rt, clock, {}, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1030.0, 30))
        self.assertEqual(len(clock.sleeps), 30)
        self.assertEqual(len(rt.logs), 1)

    def test_a_loop_s_start_seen_in_the_state_file_holds(self):
        clock = Clock()
        loop_c = {"c": _holder("t3", 1001.0)}
        c_idle = {"c": ("idle", "t3", 0)}
        views = [{**TURNED_A, **c_idle}, {**TURNED_A, **c_idle}, {**TURNED_A, "c": ("idle", "t3", 1)}]
        rt = FakeRuntime(_Team({1: loop_c}), clock, views)
        st = {}
        up(rt, clock, st, ["a", "b"])
        self.assertEqual(rt.starts[1], ("b", False, 1003.0, 3))
        self.assertEqual(clock.sleeps, [1, 1, 1])
        self.assertEqual(st["c"]["starting_at"], 1001.0)

    HOLDERS = {"a": _holder("t1", 990.0), "c": _holder("t3", 995.0)}
    POLL_1 = {"a": ("idle", "t1", 1), "c": ("idle", "t3", 0)}


@pytest.mark.parametrize("views, halted_before, st, sleeps, observations, log_count", [
    pytest.param([IDLE_A], False, {"a": _holder("t1", T0)}, [1], None, None, id="halt-during-wait"),
    pytest.param([], True, {}, [], None, 1, id="halt-before"),
    pytest.param([{**TURNED_A, "b": ("idle", "t2", 0)}], False,
                 {"a": _holder("t1", T0), "b": _holder("t2", T0)}, None, 1, 2, id="halt-before-present"),
])
def test_up_start_halted(views, halted_before, st, sleeps, observations, log_count):
    clock = Clock()
    rt = FakeRuntime(_Team(None), clock, views)
    rt.team.halted = lambda: halted_before or clock.t > T0
    assert not up_start(clock, rt, rt.team.session("b"), st, False, partial(listed_seats, rt.terminals, rt.team))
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
    pytest.param({"a": ("absent", None, None), "c": ("idle", "t3", 1)}, {},
                 [("b", False, 1002.0, 2)], [1, 1], id="seen-turn-survives-reload"),
])
def test_up_start_reloaded_holders(second_view, disk_at, starts, sleeps):
    clock = Clock()
    rt = FakeRuntime(_Team(disk_at), clock, [UpStartTests.POLL_1, second_view])
    rt.team.disk = copy.deepcopy(UpStartTests.HOLDERS)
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
    rt = FakeRuntime(_Team(None), clock, [], result=start_result)
    assert up(rt, clock, state, ["b"], resume=resume) == expected_result
    assert rt.starts == starts
    if check_no_wait:
        assert state["b"]["reason"] == "up"
        assert clock.sleeps == []
        assert rt.observes == 0
        assert rt.team.loads == 0


@pytest.mark.parametrize("views, result, starts, observations, wait_logs, present_token, absent_token", [
    pytest.param([{"a": ("working", "t1", 0)}, TURNED_A], [True, True],
                 [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)], 2, None, None, None, id="working-before-turn"),
    pytest.param([IDLE_A, TURNED_A], [True, True], [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)],
                 None, ["start Coord-b waits: a started 0s ago and has not shown its first turn"], None, None,
                 id="wait-first-turn"),
    pytest.param([{**IDLE_A, "b": ("absent", None, None)}, {**TURNED_A, "b": ("idle", "t2", 0)}],
                 [True, False], [("a", False, 1000.0, 0)], 2, None, "already running", None, id="already-present"),
    pytest.param([{**TURNED_A, "b": ("absent", None, None)}], [True, True],
                 [("a", False, 1000.0, 0), ("b", False, 1001.0, 1)], 1, None, None, None, id="absent"),
    pytest.param([IDLE_A, TURNED_A], [True, True], [("a", False, 1000.0, 0), ("b", False, 1002.0, 2)],
                 2, None, None, "already running", id="omitted"),
])
def test_up_start_after_observation(views, result, starts, observations, wait_logs, present_token, absent_token):
    clock = Clock()
    concurrent = {i: {"b": _holder(view["b"][1], T0 + i)} for i, view in enumerate(views, 1)
                  if "b" in view and view["b"][1] is not None}
    rt = FakeRuntime(_Team(concurrent), clock, views)
    assert up(rt, clock, {}, ["a", "b"]) == result
    assert rt.starts == starts
    if observations is not None:
        assert rt.observes == observations
    if wait_logs is not None:
        assert clock.sleeps == [1, 1]
        assert rt.logs == wait_logs
    if present_token is not None:
        assert len(rt.logs) == 2
        assert "Coord-b" in rt.logs[1]
        assert present_token in rt.logs[1]
        assert "idle" in rt.logs[1]
    if absent_token is not None:
        assert not any(absent_token in line for line in rt.logs)

