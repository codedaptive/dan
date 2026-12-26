# codechi:test zut
"""codeteam v2 unit tests: the loop's rules (scheduler plan and bundle)."""
import unittest

import pytest
from dan.model.mail import RUNTIME
from dan.scheduler.bundle import bundle  # noqa: E402
from dan.scheduler.constants import BUNDLE_MAX

from loop_support import NOW, P, S, delivered  # noqa: E402


def stops(acts, key):
    # plan's stop actions carry a reason, ("stop", key, reason): match any reason, so a stop for
    # any cause fails the check.
    return [x for x in acts if x[0] == "stop" and x[1] == key]


class PlanTests(unittest.TestCase):
    def test_deliver_oldest_waiting_session_first(self):
        acts = P(status={"orc": "idle", "a": "idle", "b": "idle"},
                 pending={"orc": [(1, NOW - 1)], "a": [(2, NOW - 30)], "b": [(3, NOW - 60)]})
        self.assertEqual([a[1] for a in acts if a[0] == "deliver"], ["b", "a", "orc"])

    def test_deliver_only_when_ready(self):
        pend = {"a": [(1, NOW - 5)]}
        for s, want in (("idle", True), ("done", True), ("working", False), ("blocked", False), ("unknown", False)):
            with self.subTest(status=s):
                acts = P(status={"orc": "idle", "a": s, "b": "absent"}, pending=pend)
                self.assertEqual(("deliver", "a", (1,)) in acts, want, s)

    def test_plan_table_deliver_prompt(self):
        cold = {"a": {"state_since": NOW - 600}}
        warm = {"a": {"state_since": NOW - 20}}
        cases = (
            ("bundle", {"pending": {"a": [(1, NOW - 9), (2, NOW - 5)]}}, [(1, 2)]),
            ("awaiting turn", {"pending": {"a": [(3, NOW - 5)]},
                               "st": {"a": {"awaiting_turn": True, "delivered_at": NOW - 3}}}, None),
            ("grace passed", {"pending": {"a": [(3, NOW - 5)]},
                              "st": {"a": {"awaiting_turn": True, "delivered_at": NOW - 60}}}, [(3,)]),
            ("gather waits", {"pending": {"a": [(1, NOW - 10)]}, "st": cold, "gather_s": 30}, None),
            ("gather sends", {"pending": {"a": [(1, NOW - 31), (2, NOW - 1)]}, "st": cold,
                              "gather_s": 30}, [(1, 2)]),
            ("warm", {"pending": {"a": [(1, NOW - 1)]}, "st": warm, "gather_s": 30, "warm_s": 240}, [(1,)]),
            ("runtime first", {"pending": {"a": [(1, NOW - 1, RUNTIME), (2, NOW - 1, "NOTE")]},
                               "st": cold, "gather_s": 30}, [(1,)]),
            ("runtime after note", {"pending": {"a": [(1, NOW - 40, "NOTE"), (2, NOW - 40, RUNTIME),
                                                      (3, NOW - 40, "NOTE")]}, "gather_s": 30}, [(1,)]),
        )
        for name, kwargs, expected in cases:
            with self.subTest(name=name):
                actual = delivered(P(status={"a": "idle"}, **kwargs), "a")
                if expected is None:
                    self.assertFalse(actual)
                else:
                    self.assertEqual(actual, expected)

    def test_bundle_size_cap(self):
        items = [(i, NOW - 60) for i in range(1, BUNDLE_MAX + 3)]
        self.assertEqual(bundle(items, NOW, 30), tuple(range(1, BUNDLE_MAX + 1)))

    def test_first_turn_delivery_cases(self):
        pend = {"a": [(1, NOW - 5)]}
        cases = (
            ("not seen", {"starting_at": NOW - 10, "first_turn_seen": False}, None),
            ("seen", {"starting_at": NOW - 10, "first_turn_seen": True}, [(1,)]),
            ("grace over", {"starting_at": NOW - 500, "first_turn_seen": False}, [(1,)]),
            ("quiet after start", {"starting_at": NOW - 40, "first_turn_seen": False, "state_since": NOW - 20}, [(1,)]),
            ("just idle", {"starting_at": NOW - 8, "first_turn_seen": False, "state_since": NOW - 3}, None),
        )
        for name, record, expected in cases:
            with self.subTest(name=name):
                actual = delivered(P(status={"a": "idle"}, pending=pend, st={"a": record}), "a")
                if expected is None:
                    self.assertFalse(actual)
                else:
                    self.assertEqual(actual, expected)

    def test_plan_table_start_and_hold(self):
        cases = (
            ("oldest mail first", {"status": {"orc": "idle", "a": "absent", "b": "absent"},
                                   "pending": {"a": [(1, NOW - 50)], "b": [(2, NOW - 10)]}, "cap": 1},
             (("start", "a"),), (("start", "b"),)),
            ("already starting", {"status": {"a": "absent"}, "pending": {"a": [(1, NOW)]},
                                  "st": {"a": {"starting_at": NOW - 10}}}, (), (("start", "a"),)),
            ("launch within cap", {"status": {"a": "absent", "b": "absent"},
                                   "st": {"b": {"wake_requested": NOW - 5}}, "cap": 1}, (("start", "b"),), ()),
            ("launch at cap", {"status": {"a": "working", "b": "absent"},
                               "st": {"b": {"wake_requested": NOW - 5}}, "cap": 1}, (), (("start", "b"),)),
            ("staff outside cap", {"status": {"orc": "absent", "a": "idle", "b": "idle"},
                                   "pending": {"orc": [(5, NOW)]}, "cap": 0}, (("start", "orc"),), ()),
            ("held absent", {"status": {"orc": "absent"}, "pending": {"orc": [(1, NOW - 60)]},
                             "held": {"orc"}}, (), (("start", "orc"),)),
            ("held wake", {"status": {"a": "absent"}, "st": {"a": {"wake_requested": NOW - 5}},
                           "held": {"a"}}, (), (("start", "a"),)),
            ("held idle", {"status": {"orc": "idle"}, "pending": {"orc": [(1, NOW - 60)]},
                           "held": {"orc"}}, (), ()),
        )
        for name, kwargs, present, absent in cases:
            with self.subTest(name=name):
                acts = P(**kwargs)
                for action in present:
                    self.assertIn(action, acts)
                for action in absent:
                    self.assertNotIn(action, acts)
                if name == "held idle":
                    self.assertFalse(delivered(acts, "orc"))

    def test_swap_idle_lane_at_cap(self):
        pend = {"b": [(2, NOW - 10)]}
        st = {"a": {"state_since": NOW - 25 * 60}}
        acts = P(status={"a": "idle", "b": "absent"}, pending=pend, st=st, cap=1)
        self.assertIn(("stop", "a", "swap"), acts)
        self.assertNotIn(("start", "b"), acts)
        # not idle long enough: no swap
        acts = P(status={"a": "idle", "b": "absent"}, pending=pend, st={"a": {"state_since": NOW - 60}}, cap=1)
        self.assertFalse(stops(acts, "a"))
        # never swap a lane that is working
        acts = P(status={"a": "working", "b": "absent"}, pending=pend, st=st, cap=1)
        self.assertFalse(stops(acts, "a"))

    def test_over_cap_cases(self):
        st = {"a": {"state_since": NOW - 300}, "b": {"state_since": NOW - 600}}
        cases = (
            ("idle longest", {"a": "done", "b": "idle"}, [("stop", "b", "swap")]),
            ("working", {"a": "working", "b": "working"}, None),
        )
        for name, status, expected in cases:
            with self.subTest(name=name):
                acts = P(status=status, st=st, cap=1, swap_idle_min=1)
                stopped = [x for x in acts if x[0] == "stop"]
                if expected is None:
                    self.assertFalse(stopped)
                else:
                    self.assertEqual(stopped, expected)

    def test_swap_passes_over_a_lane_held_by_its_screen(self):
        sessions = S + [("c", "lane")]
        cases = (
            ("view", {"view": "request-lead", "view_since": NOW - 40 * 60}),
            ("draft", {"draft_since": NOW - 40 * 60}),
        )
        for name, hold in cases:
            with self.subTest(name=name):
                st = {"a": {"state_since": NOW - 40 * 60, **hold}, "b": {"state_since": NOW - 25 * 60}}
                acts = P(sessions=sessions, status={"a": "idle", "b": "idle", "c": "absent"},
                         pending={"c": [(3, NOW - 10)]}, st=st, cap=2)
                self.assertIn(("stop", "b", "swap"), acts)
                self.assertFalse([x for x in acts if x[0] == "stop" and x[1] == "a"])
                acts = P(status={"a": "idle", "b": "idle"}, st=st, cap=1, swap_idle_min=1)
                self.assertEqual([x for x in acts if x[0] == "stop"], [("stop", "b", "swap")])
                long_idle = {"a": {"state_since": NOW - 7 * 3600, **hold}}
                acts = P(status={"a": "idle"}, st=long_idle, idle_exit_min=360)
                self.assertFalse(stops(acts, "a"))
                if name == "view":
                    acts = P(status={"a": "idle"}, st={"a": {"state_since": NOW - 7 * 3600}}, idle_exit_min=360)
                    self.assertIn(("stop", "a", "idle"), acts)

    def test_swap_and_over_cap_pass_over_a_lane_on_hold(self):
        """A lane the user put on hold stays as it is: the cap swap and the over-cap pass take another idle lane,
        and when the only idle lane is on hold, nothing is stopped."""
        sessions = S + [("c", "lane")]
        st = {"a": {"state_since": NOW - 40 * 60}, "b": {"state_since": NOW - 25 * 60}}
        # cap swap: a idled longest but is on hold, so b makes room for c
        acts = P(sessions=sessions, status={"a": "idle", "b": "idle", "c": "absent"},
                 pending={"c": [(3, NOW - 10)]}, st=st, cap=2, held={"a"})
        self.assertIn(("stop", "b", "swap"), acts)
        self.assertFalse([x for x in acts if x[0] == "stop" and x[1] == "a"])
        # over the cap: a idled longest but is on hold, so b goes
        acts = P(status={"a": "idle", "b": "idle"}, st=st, cap=1, swap_idle_min=1, held={"a"})
        self.assertEqual([x for x in acts if x[0] == "stop"], [("stop", "b", "swap")])
        # the only idle lane is on hold: no swap, b waits for a slot
        acts = P(status={"a": "idle", "b": "absent"}, pending={"b": [(2, NOW - 10)]},
                 st={"a": {"state_since": NOW - 40 * 60}}, cap=1, held={"a"})
        self.assertFalse([x for x in acts if x[0] == "stop"])
        self.assertNotIn(("start", "b"), acts)              # a on hold still holds its slot against the cap

    def test_leaving_lane(self):
        st = {"a": {"state_since": NOW - 600, "stopping_at": NOW - 10},
              "b": {"state_since": NOW - 600}}
        # a is leaving: it does not count against the cap, so b is not stopped as well
        acts = P(status={"a": "blocked", "b": "idle"}, st=st, cap=1, swap_idle_min=1)
        self.assertFalse(stops(acts, "b"))
        self.assertIn(("confirm_exit", "a"), acts)
        self.assertFalse([x for x in acts if x[0] == "alert"])
        st["a"]["exit_confirmed"] = True
        st["a"]["dialog_checked"] = st["a"]["state_since"]
        self.assertNotIn(("confirm_exit", "a"), P(status={"a": "blocked", "b": "idle"}, st=st, cap=1))

    def test_blocked_alert_cases(self):
        cases = (
            ("long blocked", {"state_since": NOW - 300}, ("alert", "a", 5.0)),
            ("already alerted", {"state_since": NOW - 300, "alerted": True}, None),
            ("recently blocked", {"state_since": NOW - 30}, None),
        )
        for name, record, expected in cases:
            with self.subTest(name=name):
                acts = P(status={"a": "blocked"}, st={"a": record})
                if expected is None:
                    self.assertFalse([x for x in acts if x[0] == "alert"])
                else:
                    self.assertIn(expected, acts)


@pytest.mark.parametrize("status, record, expected", [
    ("idle", {"awaiting_turn": True, "delivered_at": NOW - 60, "last_mids": [7, 8]},
     [("redeliver", "a", (7, 8))]),
    ("idle", {"awaiting_turn": True, "delivered_at": NOW - 5, "last_mids": [7, 8]}, []),
    ("idle", {"awaiting_turn": True, "delivered_at": NOW - 60, "last_mid": 7},
     [("redeliver", "a", (7,))]),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 60, "last_mids": [4]}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 31, "last_mids": [4]}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 50, "last_mids": [4], "compacting": True}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 600, "last_mids": [4], "compacting": True}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 50, "last_mids": [4], "compacting": False}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 51, "last_mids": [4]}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 3600, "last_mids": [4]}, []),
    ("working", {"awaiting_turn": True, "delivered_at": NOW - 3600, "last_mids": [4], "compacting": True}, []),
])
def test_plan_table_redeliver(status, record, expected):
    acts = P(status={"a": status}, st={"a": record}, pending={"a": [(9, NOW - 5)]}, between_turns={"a"})
    assert [a for a in acts if a[0] in ("deliver", "redeliver") and a[1] == "a"] == expected


@pytest.mark.parametrize("status, age, extra, expected", [
    pytest.param("working", 3600, {}, [("alert", "a", 60.0, "working")], id="stuck"),
    pytest.param("working", 3600, {"alerted": True}, [], id="already-alerted"),
    pytest.param("working", 60, {}, [], id="within-grace"),
    pytest.param("working", 120, {}, [("alert", "a", 2.0, "working")], id="deadline"),
    pytest.param("working", 180, {"alerted": False}, [("alert", "a", 3.0, "working")], id="new-episode"),
    pytest.param("working", 3600, {"stopping_at": NOW - 10}, [], id="leaving"),
    pytest.param("working", 300, {"compacting": True}, [], id="compacting-within-grace"),
    pytest.param("working", 600, {"compacting": True}, [("alert", "a", 10.0, "working")], id="compacting-past-grace"),
    pytest.param("idle", 3600, {}, [], id="ready"),
])
def test_plan_working_awaiting_turn_alert(status, age, extra, expected):
    record = {"awaiting_turn": True, "last_mids": [4], "delivered_at": NOW - age, **extra}
    acts = P(status={"a": status}, st={"a": record}, pending={"a": [(9, NOW - 5)]}, between_turns={"a"})
    assert [a for a in acts if a[0] == "alert" and a[1] == "a"] == expected
    if status == "idle":
        assert ("redeliver", "a", (4,)) in acts


@pytest.mark.parametrize("kind, retry_at, expected", [
    ("idle", NOW + 1, []),
    ("idle", NOW, [("stop", "a", "idle")]),
    ("idle", NOW - 1, [("stop", "a", "idle")]),
    ("swap", NOW + 1, [("stop", "b", "swap")]),
    ("swap", NOW, [("stop", "a", "swap")]),
    ("over-cap", NOW + 1, [("stop", "b", "swap")]),
    ("over-cap", NOW, [("stop", "a", "swap")]),
])
def test_plan_stop_retry(kind, retry_at, expected):
    st = {"a": {"state_since": NOW - 7 * 3600, "stop_retry_at": retry_at},
          "b": {"state_since": NOW - 25 * 60}}
    if kind == "idle":
        acts = P(status={"a": "idle"}, st=st, idle_exit_min=360)
    elif kind == "swap":
        acts = P(sessions=S + [("c", "lane")], status={"a": "idle", "b": "idle", "c": "absent"},
                 pending={"c": [(3, NOW - 10)]}, st=st, cap=2)
    else:
        acts = P(status={"a": "idle", "b": "idle"}, st=st, cap=1, swap_idle_min=1)
    assert [a for a in acts if a[0] == "stop"] == expected


class BundleRideAlongTests(unittest.TestCase):
    def test_ride_alongs_before_a_runtime_command_do_not_block_it(self):
        """Ride-alongs alone before a runtime command: the command goes next (2026-11-06, aimodel's orc stuck 3 h)."""
        items = [(1, NOW - 900, "REQUEST", 1), (2, NOW - 800, "REQUEST", 1), (3, NOW - 700, "RUNTIME", 0),
                 (4, NOW - 600, "NOTE", 0)]
        self.assertEqual(bundle(items, NOW, 0), (3,))
        # after it, the real message goes and the ride-alongs ride with it
        self.assertEqual(bundle([items[0], items[1], items[3]], NOW, 0), (4, 1, 2))

    def test_a_real_message_before_a_runtime_command_still_goes_first(self):
        items = [(1, NOW - 900, "REQUEST", 1), (2, NOW - 800, "NOTE", 0), (3, NOW - 700, "RUNTIME", 0)]
        self.assertEqual(bundle(items, NOW, 0), (2, 1))


class RideAndExitPlanTests(unittest.TestCase):
    def test_ride_along_never_starts_or_wakes(self):
        ride = {"orc": [(1, NOW - 600, "REQUEST", 1)], "a": [(2, NOW - 600, "NOTE", 1)]}
        acts = P(status={"orc": "absent", "a": "absent"}, pending=ride)
        self.assertFalse([x for x in acts if x[0] == "start"])
        acts = P(status={"orc": "idle", "a": "idle"}, pending=ride)
        self.assertFalse([x for x in acts if x[0] == "deliver"])
        both = {"orc": [(1, NOW - 600, "REQUEST", 1), (3, NOW - 60, "NOTE", 0)]}
        self.assertEqual(delivered(P(status={"orc": "idle"}, pending=both), "orc"), [(3, 1)])

    def test_idle_exit(self):
        st = {"a": {"state_since": NOW - 7 * 3600}, "orc": {"state_since": NOW - 7 * 3600},
              "dir": {"state_since": NOW - 7 * 3600}, "b": {"state_since": NOW - 3600}}
        acts = P(sessions=S + [("dir", "staff")], status={"a": "idle", "orc": "idle", "dir": "idle", "b": "idle"},
                 st=st, idle_exit_min=360, keep_awake={"orc", "dir"})
        self.assertIn(("stop", "a", "idle"), acts)
        self.assertFalse(stops(acts, "orc"))
        self.assertFalse(stops(acts, "dir"))
        self.assertFalse(stops(acts, "b"))
        acts = P(status={"a": "idle"}, st=st, idle_exit_min=360, pending={"a": [(1, NOW, "NOTE", 0)]})
        self.assertFalse(stops(acts, "a"))
        self.assertFalse(stops(P(status={"a": "idle"}, st=st, idle_exit_min=0), "a"))
        self.assertFalse(stops(P(status={"a": "idle"}, st=st, idle_exit_min=360, held={"a"}), "a"))
