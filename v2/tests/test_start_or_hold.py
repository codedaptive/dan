"""start_or_hold (work order start-agent-check): a planned start is made, resuming per start_resumes, unless another
session's start holds it. Unit tests: a fake runtime records starts and logs."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.start_or_hold import start_or_hold  # noqa: E402

NOW = 1_000_000.0


class FakeRuntime:
    def __init__(self, cfg=None, result=True):
        self.team = SimpleNamespace(cfg=cfg or {})
        self.starts = []
        self.logs = []
        self.log = self.logs.append
        self.result = result

    def start(self, s, st, resume=False):
        self.starts.append((s.key, resume))
        return self.result


def session(key):
    return SimpleNamespace(key=key, display=f"Coord-{key}")


class StartOrHoldTests(unittest.TestCase):
    def test_nothing_holding_starts_fresh(self):
        rt = FakeRuntime()
        self.assertIs(start_or_hold(rt, session("b"), {"b": {"sid": "s-old"}}, NOW), True)
        self.assertEqual(rt.starts, [("b", False)])

    def test_a_start_asked_to_resume_resumes(self):
        rt = FakeRuntime()
        start_or_hold(rt, session("b"), {"b": {"sid": "s-old", "agents_resume": True}}, NOW)
        self.assertEqual(rt.starts, [("b", True)])

    def test_the_team_s_resume_setting_resumes(self):
        rt = FakeRuntime(cfg={"resume": True})
        start_or_hold(rt, session("b"), {"b": {"sid": "s-old"}}, NOW)
        self.assertEqual(rt.starts, [("b", True)])

    def test_a_refused_start_is_not_a_start(self):
        rt = FakeRuntime(result=False)
        self.assertIs(start_or_hold(rt, session("b"), {}, NOW), False)
        self.assertEqual(rt.starts, [("b", False)])

    def test_held_starts_nothing_and_names_the_holder(self):
        rt = FakeRuntime()
        st = {"a": {"starting_at": NOW - 12, "first_turn_seen": False}}
        self.assertIs(start_or_hold(rt, session("b"), st, NOW), False)
        self.assertEqual(rt.starts, [])
        self.assertEqual(rt.logs, ["start Coord-b held: a started 12s ago and has not shown its first turn"])

    def test_a_start_earlier_in_the_same_tick_shows_as_zero_seconds_ago(self):
        rt = FakeRuntime()
        st = {"a": {"starting_at": NOW + 3}}
        self.assertIs(start_or_hold(rt, session("b"), st, NOW), False)
        self.assertEqual(rt.logs, ["start Coord-b held: a started 0s ago and has not shown its first turn"])


if __name__ == "__main__":
    unittest.main()
