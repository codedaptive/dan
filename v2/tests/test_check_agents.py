"""check_agents (work order start-agent-check): after a start's first turn, the agents its transcript listed are
compared with its agent file's Agent(...) allow-list. Missing ones: one resume; still missing after it: one NOTE to
the orchestrator and one notice, never a second resume. Unit tests: a fake runtime, and the module's file readers
and session_agent_file patched over in-memory files and transcripts."""
import datetime as dt
import importlib
import sys
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
mod = importlib.import_module("codeteam2.check_agents")
check_agents = mod.check_agents

UTC = dt.timezone.utc
S0 = dt.datetime(2026, 11, 19, 19, 42, 0, tzinfo=UTC).timestamp()       # the first start
S1 = dt.datetime(2026, 11, 19, 19, 45, 0, tzinfo=UTC).timestamp()       # the resumed start
NOW = S0 + 60

AGENTS = Path("/w/a/.claude/agents")
AGENT_FILE = AGENTS / "zone-coordinator.md"
ALLOWED = ["request-lead", "change-reviewer", "test-runner"]
AGENT_TEXT = ("---\nname: zone-coordinator\ntools: Read, Bash, Agent(request-lead, change-reviewer, test-runner), "
              "TaskCreate\nmodel: opus\n---\n# Role\n")


def listing(stamp, added, initial=True):
    return {"type": "attachment", "timestamp": stamp, "isSidechain": False,
            "attachment": {"type": "agent_listing_delta", "addedTypes": list(added), "builtInTypes": [],
                           "builtInPluginTypes": [], "removedTypes": [], "isInitial": initial,
                           "showConcurrencyNote": True}}


def session(key):
    kind = "staff" if key == "orc" else "lane"
    return SimpleNamespace(key=key, display=f"Coord-{key}", kind=kind, agent=f"fake-{key}", cwd=Path(f"/w/{key}"))


class FakeRuntime:
    def __init__(self):
        self.disk = {}                  # the team's state file
        self.team = SimpleNamespace(cfg={}, t=SimpleNamespace(orc_name=lambda: "Orc-Fake"), state_lock=nullcontext,
                                    _read_state=lambda: self.disk, _write_state=self._write_state)
        self.notes = []
        self.notified = []
        self.logs = []
        self.stops = []
        self.stop_result = True
        self.waits = False
        self.transcripts = {}           # sid -> transcript path
        self.store = SimpleNamespace(add=lambda *a, **k: self.notes.append(a))
        self.herdr = SimpleNamespace(notify=lambda *a, **k: self.notified.append(a))
        self.log = self.logs.append

    def _write_state(self, st):
        self.disk = st

    def transcript(self, rec):
        return self.transcripts.get(rec.get("sid"))

    def stop(self, s, st, reason="asked"):
        self.stops.append((s.key, reason, st))
        return self.stop_result

    def _waits(self):
        return self.waits


class CheckAgentsTests(unittest.TestCase):
    def setUp(self):
        self.rt = FakeRuntime()
        self.files = {str(AGENT_FILE): AGENT_TEXT}
        self.exists = {str(AGENTS / f"{n}.md") for n in ALLOWED}
        self.records = {}               # transcript path -> records
        self.agent_files = {"a": AGENT_FILE, "b": AGENT_FILE, "orc": AGENT_FILE}
        self.reads = []

        def read_text(path):
            if str(path) not in self.files:
                raise OSError(f"no {path}")
            return self.files[str(path)]

        def read_records(path):
            self.reads.append(str(path))
            return self.records.get(str(path), [])

        def agent_file(team, s):
            found = self.agent_files[s.key]
            if isinstance(found, Exception):
                raise found
            return found

        for name, fake in (("_read_text", read_text), ("_exists", lambda path: str(path) in self.exists),
                           ("_read_records", read_records), ("session_agent_file", agent_file)):
            p = patch.object(mod, name, fake)
            p.start()
            self.addCleanup(p.stop)

    def started(self, key, listed, starting_at=S0, stamp="2026-11-19T19:42:05.892Z", **rec):
        """A session started at starting_at whose first turn ran, its transcript listing `listed`."""
        path = f"/t/{key}.jsonl"
        self.rt.transcripts[f"sid-{key}"] = path
        self.records[path] = [] if listed is None else [listing(stamp, listed)]
        return {"sid": f"sid-{key}", "starting_at": starting_at, "first_turn_seen": True, **rec}

    def run_check(self, st, status=None, now=NOW, held=frozenset()):
        keys = list(st)
        check_agents(self.rt, {k: session(k) for k in keys}, status or {k: "idle" for k in keys}, st, now,
                     set(held))

    def assertQuiet(self):
        self.assertEqual(self.rt.stops, [])
        self.assertEqual(self.rt.notes, [])
        self.assertEqual(self.rt.notified, [])

    # ---------------------------------------------------------------- the three outcomes
    def test_none_missing_marks_the_start_checked_and_does_nothing_else(self):
        st = {"a": self.started("a", ALLOWED + ["port-coder-3"])}
        self.run_check(st)
        self.assertQuiet()
        self.assertEqual(st["a"]["agents_checked"], S0)
        self.assertFalse(st["a"]["agents_resume"])
        self.assertIsNone(st["a"]["agents_resumed"])
        self.run_check(st)
        self.assertQuiet()

    def test_missing_resumes_once(self):
        st = {"a": self.started("a", ["request-lead", "change-reviewer"])}
        self.run_check(st)
        self.assertEqual(self.rt.stops, [("a", "agents", st)])
        self.assertEqual(self.rt.notes, [])
        self.assertEqual(self.rt.notified, [])
        self.assertEqual(st["a"]["agents_checked"], S0)
        self.assertEqual(st["a"]["agents_resumed"], S0)
        self.assertIs(st["a"]["agents_resume"], True)
        self.assertEqual(st["a"]["wake_requested"], NOW)
        self.run_check(st)
        self.assertEqual(len(self.rt.stops), 1)

    def test_still_missing_after_the_resume_alerts_once_and_never_resumes_again(self):
        rec = self.started("a", ["request-lead"], starting_at=S1, stamp="2026-11-19T19:45:04.200Z",
                           agents_checked=S0, agents_resumed=S0, agents_resume=True)
        # the first start's complete listing is earlier in the same file and does not count
        self.records["/t/a.jsonl"].insert(0, listing("2026-11-19T19:42:05.892Z", ALLOWED))
        st = {"a": rec}
        for _ in range(4):
            self.run_check(st, now=S1 + 60)
        self.assertEqual(self.rt.stops, [])
        self.assertEqual(len(self.rt.notes), 1)
        channel, sender, kind, recipient, target, text = self.rt.notes[0]
        self.assertEqual((channel, sender, kind, recipient, target), ("general", "codeteam", "NOTE", "Orc-Fake", "orc"))
        self.assertIn("change-reviewer", text)
        self.assertIn("test-runner", text)
        self.assertEqual(len(self.rt.notified), 1)
        self.assertIn("change-reviewer", self.rt.notified[0][1])
        self.assertIn("test-runner", self.rt.notified[0][1])
        self.assertEqual(st["a"]["agents_checked"], S1)
        self.assertIsNone(st["a"]["agents_resumed"])
        self.assertIs(st["a"]["agents_resume"], False)

    def test_the_orchestrator_still_missing_gets_a_notice_and_no_note_to_itself(self):
        st = {"orc": self.started("orc", [], starting_at=S1, stamp="2026-11-19T19:45:04Z",
                                  agents_checked=S0, agents_resumed=S0)}
        self.run_check(st, now=S1 + 60)
        self.assertEqual(self.rt.notes, [])
        self.assertEqual(len(self.rt.notified), 1)
        self.assertEqual(self.rt.stops, [])
        self.assertEqual(st["orc"]["agents_checked"], S1)

    # ---------------------------------------------------------------- the resume waits or fails
    def test_no_stop_while_the_loop_waits_for_a_fresh_observation(self):
        self.rt.waits = True
        st = {"a": self.started("a", ["request-lead"])}
        self.run_check(st)
        self.assertQuiet()
        self.assertNotEqual(st["a"].get("agents_checked"), S0)
        self.assertFalse(st["a"].get("agents_resume"))

    def test_a_refused_stop_marks_nothing(self):
        self.rt.stop_result = False
        st = {"a": self.started("a", ["request-lead"])}
        self.run_check(st)
        self.assertEqual(self.rt.stops, [("a", "agents", st)])
        self.assertNotEqual(st["a"].get("agents_checked"), S0)
        self.assertFalse(st["a"].get("agents_resume"))
        self.assertFalse(st["a"].get("agents_resumed"))
        self.assertFalse(st["a"].get("wake_requested"))
        self.rt.stop_result = True
        self.run_check(st)                                  # tried again on the next tick
        self.assertEqual(len(self.rt.stops), 2)
        self.assertIs(st["a"]["agents_resume"], True)

    # ---------------------------------------------------------------- the resume cancelled for background work
    def test_the_resume_records_the_missing_names(self):
        st = {"a": self.started("a", ["request-lead"])}
        self.run_check(st)
        self.assertEqual(st["a"]["agents_missing"], ["change-reviewer", "test-runner"])

    def resumed(self, **fields):
        """A start the check stopped for its resume, whose exit confirm_exit then cancelled (unless fields say)."""
        rec = self.started("a", ["request-lead"], agents_checked=S0, agents_resumed=S0, agents_resume=True,
                           wake_requested=S0 + 30, agents_missing=["change-reviewer", "test-runner"],
                           stopping_at=None, stop_reason="agents", bg_until=NOW + 500)
        rec.update(fields)
        return {"a": rec}

    def test_a_cancelled_resume_alerts_at_once_and_only_once(self):
        st = self.resumed()
        self.run_check(st)
        self.assertEqual(self.rt.stops, [])
        self.assertEqual(len(self.rt.notes), 1)
        channel, sender, kind, recipient, target, text = self.rt.notes[0]
        self.assertEqual((channel, sender, kind, recipient, target), ("general", "codeteam", "NOTE", "Orc-Fake", "orc"))
        self.assertIn("change-reviewer", text)
        self.assertIn("test-runner", text)
        self.assertIn("background work", text)
        self.assertEqual(len(self.rt.notified), 1)
        self.assertIn("change-reviewer", self.rt.notified[0][1])
        self.assertIn("test-runner", self.rt.notified[0][1])
        self.assertIsNone(st["a"]["agents_resumed"])
        self.assertIs(st["a"]["agents_resume"], False)
        self.assertIsNone(st["a"]["wake_requested"])
        self.assertIsNone(st["a"]["agents_missing"])
        for _ in range(3):
            self.run_check(st)
        self.assertEqual(len(self.rt.notes), 1)
        self.assertEqual(len(self.rt.notified), 1)
        self.assertEqual(self.rt.stops, [])

    def test_a_cancelled_resume_clears_its_wake_on_disk_too(self):
        st = self.resumed()
        self.rt.disk = {"a": {"wake_requested": S0 + 30}}
        self.run_check(st)
        self.assertIsNone(self.rt.disk["a"]["wake_requested"])

    def test_a_cancelled_resume_leaves_a_later_wake_on_disk(self):
        st = self.resumed()
        self.rt.disk = {"a": {"wake_requested": S0 + 90}}
        self.run_check(st)
        self.assertEqual(self.rt.disk["a"]["wake_requested"], S0 + 90)

    def test_a_cancelled_resume_in_a_working_session_alerts(self):
        st = self.resumed()
        self.run_check(st, status={"a": "working"})
        self.assertEqual(len(self.rt.notified), 1)

    def test_an_exit_still_pending_is_not_a_cancelled_resume(self):
        st = self.resumed(stopping_at=NOW - 5, bg_until=None)
        self.run_check(st)
        self.assertQuiet()
        self.assertIs(st["a"]["agents_resume"], True)
        self.assertEqual(st["a"]["wake_requested"], S0 + 30)

    def test_an_absent_session_is_not_a_cancelled_resume(self):
        st = self.resumed()
        self.run_check(st, status={"a": "absent"})
        self.assertQuiet()
        self.assertIs(st["a"]["agents_resume"], True)

    # ---------------------------------------------------------------- no listing yet
    def test_no_listing_within_the_start_grace_decides_nothing(self):
        st = {"a": self.started("a", None)}
        self.run_check(st, now=S0 + 119)
        self.assertQuiet()
        self.assertNotIn("agents_checked", st["a"])

    def test_no_transcript_within_the_start_grace_decides_nothing(self):
        st = {"a": {"sid": "sid-none", "starting_at": S0, "first_turn_seen": True}}
        self.run_check(st, now=S0 + 60)
        self.assertQuiet()
        self.assertNotIn("agents_checked", st["a"])

    def test_no_listing_past_the_start_grace_is_given_up(self):
        st = {"a": self.started("a", None)}
        self.run_check(st, now=S0 + 120)
        self.assertQuiet()
        self.assertEqual(st["a"]["agents_checked"], S0)

    # ---------------------------------------------------------------- a resumed start that gives up
    def resumed_start(self, listed):
        """The start the check's resume made (S1), after the resume asked for at S0."""
        return {"a": self.started("a", listed, starting_at=S1, stamp="2026-11-19T19:45:04Z", agents_checked=S0,
                                  agents_resumed=S0, agents_resume=True,
                                  agents_missing=["change-reviewer", "test-runner"])}

    def assertSettled(self, rec, start):
        self.assertEqual(rec["agents_checked"], start)
        self.assertIs(rec["agents_resume"], False)
        self.assertIsNone(rec["agents_resumed"])
        self.assertIsNone(rec["agents_missing"])

    def test_a_resumed_start_with_no_listing_past_the_grace_ends_its_resume(self):
        st = self.resumed_start(None)
        self.run_check(st, now=S1 + 120)
        self.assertQuiet()
        self.assertSettled(st["a"], S1)

    def test_a_resumed_start_with_no_agent_file_ends_its_resume(self):
        self.agent_files["a"] = None
        st = self.resumed_start(["request-lead"])
        self.reads.clear()
        self.run_check(st, now=S1 + 60)
        self.assertEqual(self.reads, [])
        self.assertQuiet()
        self.assertSettled(st["a"], S1)

    def test_after_a_resumed_start_gives_up_the_next_start_missing_agents_resumes(self):
        st = self.resumed_start(None)
        self.run_check(st, now=S1 + 120)
        s2 = S1 + 600
        st["a"].update({"starting_at": s2, "first_turn_seen": True})
        self.records["/t/a.jsonl"] = [listing("2026-11-19T19:55:04Z", ["request-lead"])]
        self.run_check(st, now=s2 + 60)
        self.assertEqual(self.rt.stops, [("a", "agents", st)])
        self.assertEqual(self.rt.notes, [])
        self.assertEqual(self.rt.notified, [])
        self.assertEqual(st["a"]["agents_resumed"], s2)

    def test_a_listing_from_before_the_start_is_no_listing(self):
        st = {"a": self.started("a", ALLOWED, starting_at=S1)}       # the listing is S0's
        self.run_check(st, now=S1 + 60)
        self.assertQuiet()
        self.assertNotIn("agents_checked", st["a"])

    # ---------------------------------------------------------------- what counts as missing
    def test_an_allowed_name_without_an_agent_file_is_never_missing(self):
        self.exists.discard(str(AGENTS / "test-runner.md"))
        st = {"a": self.started("a", ["request-lead", "change-reviewer"])}
        self.run_check(st)
        self.assertQuiet()
        self.assertEqual(st["a"]["agents_checked"], S0)

    def test_no_agent_file_reads_no_transcript(self):
        cases = {"none": None, "unreadable": Path("/w/a/.claude/agents/gone.md"), "no list": Path("/w/x.md")}
        self.files["/w/x.md"] = "---\nname: x\ntools: Read, Agent, Bash\n---\n"
        for why, found in cases.items():
            with self.subTest(why=why):
                self.agent_files["a"] = found
                st = {"a": self.started("a", ["request-lead"])}
                self.reads.clear()
                self.run_check(st)
                self.assertEqual(self.reads, [])
                self.assertQuiet()
                self.assertEqual(st["a"]["agents_checked"], S0)

    # ---------------------------------------------------------------- who is checked
    def test_only_a_ready_unheld_unchecked_start_after_its_first_turn_is_checked(self):
        cases = [("no start", {"starting_at": None}, "idle", False),
                 ("first turn not seen", {"first_turn_seen": False}, "idle", False),
                 ("working", {}, "working", False),
                 ("absent", {}, "absent", False),
                 ("held", {}, "idle", True),
                 ("checked", {"agents_checked": S0}, "idle", False),
                 ("background hold", {"bg_until": NOW + 60}, "idle", False)]
        for why, fields, status, held in cases:
            with self.subTest(why=why):
                rec = self.started("a", ["request-lead"])
                rec.update(fields)
                st = {"a": rec}
                self.reads.clear()
                self.run_check(st, status={"a": status}, held={"a"} if held else set())
                self.assertQuiet()
                self.assertEqual(self.reads, [])
                self.assertEqual(st["a"].get("agents_checked"), fields.get("agents_checked"))

    def test_done_is_ready(self):
        st = {"a": self.started("a", ["request-lead"])}
        self.run_check(st, status={"a": "done"})
        self.assertEqual(self.rt.stops, [("a", "agents", st)])

    def test_an_error_in_one_session_does_not_stop_the_next(self):
        self.agent_files["a"] = RuntimeError("boom")
        st = {"a": self.started("a", ["request-lead"]), "b": self.started("b", ["request-lead"])}
        self.run_check(st)
        self.assertEqual([(k, r) for k, r, _ in self.rt.stops], [("b", "agents")])
        self.assertTrue(any("boom" in line for line in self.rt.logs), self.rt.logs)


if __name__ == "__main__":
    unittest.main()
