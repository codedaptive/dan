"""A staff session stopped by the missing-agent check is started again once, resuming, with no mail waiting (work
order staff-agent-resume). Unit tests: the real check_agents, plan and start_or_hold over a fake runtime whose stop
and start write only the record fields check_agents, plan and start_or_hold read (plus stop_reason, which
confirm_exit reads), as Runtime.stop and Runtime.start write them; check_agents' file readers are patched over an
in-memory agent file and transcript (as test_check_agents does)."""
import datetime as dt
import importlib
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
mod = importlib.import_module("codeteam2.check_agents")
from codeteam2.scheduler import plan  # noqa: E402
from codeteam2.start_or_hold import start_or_hold  # noqa: E402

UTC = dt.timezone.utc
S0 = dt.datetime(2026, 11, 20, 9, 0, 0, tzinfo=UTC).timestamp()        # the designer's start
CHECKED = S0 + 60                                                       # its first turn shown; the check runs
RESTART = S0 + 200                                                      # absent, well past the start's 120 s grace
RECHECKED = RESTART + 60                                                # the resumed start's first turn shown
LATER = RESTART + 200                                                   # absent again, past the restart's grace

AGENTS = Path("/w/designer/.claude/agents")
AGENT_FILE = AGENTS / "repo-designer.md"
ALLOWED = ["spec-guard-check", "test-scout"]
AGENT_TEXT = "---\nname: repo-designer\ntools: Read, Bash, Agent(spec-guard-check, test-scout)\nmodel: opus\n---\n"
TRANSCRIPT = "/t/designer.jsonl"


def listing(stamp):
    """An initial agent listing that lacks test-scout."""
    return {"type": "attachment", "timestamp": stamp, "isSidechain": False,
            "attachment": {"type": "agent_listing_delta", "addedTypes": ["spec-guard-check"], "builtInTypes": [],
                           "builtInPluginTypes": [], "removedTypes": [], "isInitial": True,
                           "showConcurrencyNote": True}}


DESIGNER = SimpleNamespace(key="designer", display="Designer-Fake", kind="staff", agent="fake-designer",
                           cwd=Path("/w/designer"))
SESSIONS = [("designer", "staff")]


class FakeRuntime:
    def __init__(self):
        self.team = SimpleNamespace(cfg={}, t=SimpleNamespace(m={"seats": {"orchestrator": "Orc-Fake"}}))
        self.notes = []
        self.notified = []
        self.logs = []
        self.stops = []
        self.starts = []
        self.clock = S0
        self.store = SimpleNamespace(add=lambda *a, **k: self.notes.append(a))
        self.herdr = SimpleNamespace(notify=lambda *a, **k: self.notified.append(a))
        self.log = self.logs.append

    def transcript(self, rec):
        return TRANSCRIPT if rec.get("sid") == "sid-designer" else None

    def _waits(self):
        return False

    def stop(self, s, st, reason="asked"):
        self.stops.append((s.key, reason))
        st.setdefault(s.key, {}).update({"stopping_at": self.clock, "exit_confirmed": False, "stop_reason": reason})
        return True

    def start(self, s, st, resume=False):
        # Some of the fields scheduler/runtime_start.py's Runtime.start writes into the new start's record; its clearing of
        # wake_requested is what keeps the resume to one start (test_scheduler_killed_start.py's
        # KilledStartTests.test_start_clears_wake_request checks that on the real Runtime.start).
        self.starts.append((s.key, resume))
        st.setdefault(s.key, {}).update({"starting_at": self.clock, "awaiting_turn": False, "wake_requested": None,
                                         "first_turn_seen": False, "stopping_at": None, "stop_reason": None})
        return True


def starts(acts):
    return [a for a in acts if a[0] == "start"]


class StaffAgentResumeTests(unittest.TestCase):
    def setUp(self):
        self.rt = FakeRuntime()
        self.records = [listing("2026-11-20T09:00:05Z")]
        for name, fake in (("_read_text", lambda path: AGENT_TEXT),
                           ("_exists", lambda path: str(path) in {str(AGENTS / f"{n}.md") for n in ALLOWED}),
                           ("_read_records", lambda path: list(self.records) if str(path) == TRANSCRIPT else []),
                           ("session_agent_file", lambda team, s: AGENT_FILE)):
            p = patch.object(mod, name, fake)
            p.start()
            self.addCleanup(p.stop)
        self.st = {"designer": {"sid": "sid-designer", "starting_at": S0, "first_turn_seen": True}}

    def plan_at(self, now, held=frozenset()):
        return plan(SESSIONS, {"designer": "absent"}, {}, self.st, now, 2, 30, 10, held=held)

    def check_at(self, now):
        self.rt.clock = now
        mod.check_agents(self.rt, {"designer": DESIGNER}, {"designer": "idle"}, self.st, now, set())

    def stopped_for_agents(self):
        self.check_at(CHECKED)
        self.assertEqual(self.rt.stops, [("designer", "agents")])
        self.assertIs(self.st["designer"]["agents_resume"], True)

    def test_a_staff_session_stopped_for_missing_agents_is_restarted_once_resuming(self):
        self.stopped_for_agents()
        acts = self.plan_at(RESTART)
        self.assertEqual(starts(acts), [("start", "designer")])
        self.rt.clock = RESTART
        self.assertIs(start_or_hold(self.rt, DESIGNER, self.st, RESTART), True)
        self.assertEqual(self.rt.starts, [("designer", True)])
        self.assertEqual(starts(self.plan_at(RESTART + 5)), [])          # within the restart's start grace
        # The resumed start's first turn shows; its listing (after RESTART) still lacks test-scout.
        self.st["designer"]["first_turn_seen"] = True
        self.records.append(listing("2026-11-20T09:03:25Z"))
        self.check_at(RECHECKED)
        self.assertEqual(self.rt.stops, [("designer", "agents")])        # no second stop
        self.assertEqual(len(self.rt.notes), 1)
        self.assertEqual(len(self.rt.notified), 1)
        self.assertIsNone(self.st["designer"]["wake_requested"])
        self.assertIs(self.st["designer"]["agents_resume"], False)
        self.assertEqual(starts(self.plan_at(LATER)), [])
        self.assertEqual(self.rt.starts, [("designer", True)])

    def test_a_held_staff_session_stopped_for_missing_agents_is_not_started(self):
        self.stopped_for_agents()
        self.assertEqual(starts(self.plan_at(RESTART, held={"designer"})), [])
        self.assertEqual(starts(self.plan_at(LATER, held={"designer"})), [])


if __name__ == "__main__":
    unittest.main()
