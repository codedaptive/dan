"""codeteam v2 unit tests: the loop's rules (plan) and the message store. No herdr needed."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.scheduler import plan  # noqa: E402
from codeteam2.store import RUNTIME, Store  # noqa: E402

NOW = 1_000_000.0
S = [("orc", "staff"), ("a", "lane"), ("b", "lane")]


def P(**kw):
    base = dict(sessions=S, status={}, pending={}, st={}, now=NOW, cap=16, swap_idle_min=20, blocked_alert_min=2)
    base.update(kw)
    return plan(**base)


class PlanTests(unittest.TestCase):
    def test_deliver_only_when_ready(self):
        pend = {"a": [(1, NOW - 5)]}
        for s, want in (("idle", True), ("done", True), ("working", False), ("blocked", False), ("unknown", False)):
            acts = P(status={"orc": "idle", "a": s, "b": "absent"}, pending=pend)
            self.assertEqual(("deliver", "a", 1) in acts, want, s)

    def test_one_delivery_per_turn(self):
        pend = {"a": [(1, NOW - 9), (2, NOW - 5)]}
        acts = P(status={"a": "idle"}, pending=pend)
        self.assertIn(("deliver", "a", 1), acts)
        self.assertNotIn(("deliver", "a", 2), acts)
        # just delivered, turn not seen yet: wait
        acts = P(status={"a": "idle"}, pending={"a": [(2, NOW - 5)]},
                 st={"a": {"awaiting_turn": True, "delivered_at": NOW - 3}})
        self.assertNotIn(("deliver", "a", 2), acts)
        # the grace passed with no turn seen: deliver anyway
        acts = P(status={"a": "idle"}, pending={"a": [(2, NOW - 5)]},
                 st={"a": {"awaiting_turn": True, "delivered_at": NOW - 60}})
        self.assertIn(("deliver", "a", 2), acts)

    def test_no_delivery_before_first_turn(self):
        pend = {"a": [(1, NOW - 5)]}
        st = {"a": {"starting_at": NOW - 10, "first_turn_seen": False}}
        self.assertNotIn(("deliver", "a", 1), P(status={"a": "idle"}, pending=pend, st=st))
        st["a"]["first_turn_seen"] = True
        self.assertIn(("deliver", "a", 1), P(status={"a": "idle"}, pending=pend, st=st))
        st = {"a": {"starting_at": NOW - 500, "first_turn_seen": False}}     # grace over
        self.assertIn(("deliver", "a", 1), P(status={"a": "idle"}, pending=pend, st=st))

    def test_redeliver_when_no_turn(self):
        st = {"a": {"awaiting_turn": True, "delivered_at": NOW - 60, "last_mid": 7}}
        self.assertIn(("redeliver", "a", 7), P(status={"a": "idle"}, st=st))
        st = {"a": {"awaiting_turn": True, "delivered_at": NOW - 5, "last_mid": 7}}
        self.assertNotIn(("redeliver", "a", 7), P(status={"a": "idle"}, st=st))

    def test_wake_lane_with_mail_up_to_cap(self):
        pend = {"a": [(1, NOW - 50)], "b": [(2, NOW - 10)]}
        acts = P(status={"orc": "idle", "a": "absent", "b": "absent"}, pending=pend, cap=1)
        self.assertIn(("start", "a"), acts)          # oldest mail first
        self.assertNotIn(("start", "b"), acts)

    def test_no_double_start(self):
        acts = P(status={"a": "absent"}, pending={"a": [(1, NOW)]}, st={"a": {"starting_at": NOW - 10}})
        self.assertNotIn(("start", "a"), acts)

    def test_swap_idle_lane_at_cap(self):
        pend = {"b": [(2, NOW - 10)]}
        st = {"a": {"state_since": NOW - 25 * 60}}
        acts = P(status={"a": "idle", "b": "absent"}, pending=pend, st=st, cap=1)
        self.assertIn(("stop", "a"), acts)
        self.assertNotIn(("start", "b"), acts)
        # not idle long enough: no swap
        acts = P(status={"a": "idle", "b": "absent"}, pending=pend, st={"a": {"state_since": NOW - 60}}, cap=1)
        self.assertNotIn(("stop", "a"), acts)
        # never swap a lane that has mail waiting, or one that is working
        acts = P(status={"a": "working", "b": "absent"}, pending=pend, st=st, cap=1)
        self.assertNotIn(("stop", "a"), acts)

    def test_over_cap_idle_lanes_go(self):
        st = {"a": {"state_since": NOW - 300}, "b": {"state_since": NOW - 600}}
        acts = P(status={"a": "done", "b": "idle"}, st=st, cap=1, swap_idle_min=1)
        self.assertEqual([x for x in acts if x[0] == "stop"], [("stop", "b")])   # idle longest goes
        acts = P(status={"a": "working", "b": "working"}, st=st, cap=1, swap_idle_min=1)
        self.assertFalse([x for x in acts if x[0] == "stop"])                   # never a working lane

    def test_leaving_lane(self):
        st = {"a": {"state_since": NOW - 600, "stopping_at": NOW - 10},
              "b": {"state_since": NOW - 600}}
        # a is leaving: it does not count against the cap, so b is not stopped as well
        acts = P(status={"a": "blocked", "b": "idle"}, st=st, cap=1, swap_idle_min=1)
        self.assertNotIn(("stop", "b"), acts)
        self.assertIn(("confirm_exit", "a"), acts)
        self.assertFalse([x for x in acts if x[0] == "alert"])
        st["a"]["exit_confirmed"] = True
        self.assertNotIn(("confirm_exit", "a"), P(status={"a": "blocked", "b": "idle"}, st=st, cap=1))

    def test_launch_request_wakes_within_cap(self):
        acts = P(status={"a": "absent", "b": "absent"}, st={"b": {"wake_requested": NOW - 5}}, cap=1)
        self.assertIn(("start", "b"), acts)
        acts = P(status={"a": "working", "b": "absent"}, st={"b": {"wake_requested": NOW - 5}}, cap=1)
        self.assertNotIn(("start", "b"), acts)

    def test_staff_start_without_cap(self):
        acts = P(status={"orc": "absent", "a": "idle", "b": "idle"}, pending={"orc": [(5, NOW)]}, cap=0)
        self.assertIn(("start", "orc"), acts)

    def test_blocked_alert_once(self):
        acts = P(status={"a": "blocked"}, st={"a": {"state_since": NOW - 300}})
        self.assertIn(("alert", "a", 5.0), acts)
        acts = P(status={"a": "blocked"}, st={"a": {"state_since": NOW - 300, "alerted": True}})
        self.assertFalse([x for x in acts if x[0] == "alert"])
        acts = P(status={"a": "blocked"}, st={"a": {"state_since": NOW - 30}})
        self.assertFalse([x for x in acts if x[0] == "alert"])


class RoleRewriteTests(unittest.TestCase):
    """v2 rewrites v1's watcher sentences in rendered role files: these tests fail loudly if v1's
    templates change the sentence, instead of v2 silently leaving watchers in place."""

    def test_v1_templates_still_match(self):
        from codeteam2.team import Team
        roles = Path(__file__).resolve().parent.parent.parent / "roles"
        for name in ("zone.md", "lane-owner.md", "verifier.md", "orchestrator.md", "assistant.md"):
            text = (roles / name).read_text().replace("{{watch}}", "/x/codeteam2 watch /m.toml")
            text = text.replace("{{lane}}", "alpha").replace("{{name}}", "Kong")
            self.assertRegex(text, Team.WATCHER, name)
        orc = (roles / "orchestrator.md").read_text().replace("{{watch}}", "/x/codeteam2 watch /m.toml")
        self.assertRegex(orc, Team.ORC_VIEW)
        for name in ("zone.md", "lane-owner.md"):
            self.assertIn(Team.READ_NOW, (roles / name).read_text(), name)


class StoreTests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "m.db")
            a = s.add("general", "Orc", "request", "Coord-a", "a", "do x")
            b = s.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/compact")
            self.assertEqual([m["id"] for m in s.pending("a")], [a, b])
            s.mark(a, "delivered")
            self.assertEqual([m["id"] for m in s.pending("a")], [b])
            s.mark(b, "held", "agent_blocked")
            self.assertEqual([m["id"] for m in s.pending("a")], [b])
            self.assertEqual(s.get(a)["kind"], "REQUEST")
            self.assertEqual(s.counts()["a"], {"delivered": 1, "held": 1})
            log = (Path(d) / "messages.log").read_text()
            self.assertIn("do x", log)
            self.assertNotIn("/compact", log)      # runtime commands are not team messages


if __name__ == "__main__":
    unittest.main()
