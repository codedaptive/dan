"""Loop ticks, sleep and exit-dialog interactions with a fake herdr and real stores, and Store.recent matching.

The sleep and dialog cases also use real team state files; all belong in the integration group.
"""
import datetime as dt
import os
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from codeteam2 import cli, scheduler  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import RUNTIME, Store  # noqa: E402
from conftest import (  # noqa: E402
    SCREEN_DRAFTED_SUBAGENT_VIEW,
    SCREEN_MAIN_VIEW,
    SCREEN_SUBAGENT_VIEW,
    SCREEN_SUGGESTION,
    SCREEN_TYPED,
    WRAPPED_PROMPT,
    NOW,
    AgentListPane,
    ExitDialogPane,
    FakeHerdr,
    FakeTeam,
    _jsonl,
    _record,
    owned,
    real_store,
    seed_owned,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.team = FakeTeam(self.d.name, ["a", "b"])
        self.herdr = FakeHerdr({"a": "idle", "b": "working"})
        seed_owned(self.herdr, self.team)
        self.store = Store(Path(self.d.name) / "m.db")
        self.rt = Runtime(self.team, log=lambda *_: None, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"

    def tearDown(self):
        self.store.db.close()
        self.d.cleanup()

    def test_pane_closed_after_stopped_exit(self):
        """A session codeteam stopped loses its bare-shell pane a few seconds after it exits; one that
        exited on its own keeps it (Bob, 2026-10-29)."""
        from unittest import mock
        from codeteam2 import scheduler
        clock = [1_000_000.0]
        with mock.patch.object(scheduler, "ts", lambda: clock[0]):
            self.rt.tick()
            self.team.state["a"]["stopping_at"] = clock[0]
            self.herdr.status["a"] = "absent"
            self.herdr.status["b"] = "absent"            # b exits by itself
            clock[0] += 1
            self.rt.tick()
            self.assertFalse(self.herdr.closed)          # not at once
            clock[0] += scheduler.PANE_CLOSE_DELAY_S
            self.rt.tick()
        self.assertEqual(self.herdr.closed, ["p-a"])

    def test_burst_is_one_prompt(self):
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first thing")
        m2 = self.store.add("a", "Kong", "NOTE", "Coord-a", "a", "second thing")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        agent, text = self.herdr.prompts[0]
        self.assertEqual(agent, "a")
        self.assertTrue(text.startswith("[codeteam] 2 messages"), text)
        self.assertIn("first thing", text)
        self.assertIn("second thing", text)
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2)}, {"delivered"})
        self.assertEqual(self.team.state["a"]["last_mids"], [m1, m2])
        # nothing more until the turn shows
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)

    def test_nothing_started_or_typed_while_halted(self):
        self.team.halted = lambda: True
        self.herdr.status["b"] = "absent"
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "waits")
        self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "waits too")
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])
        self.assertIsNone(self.team.launched)
        self.assertEqual(self.store.get(m1)["state"], "queued")
        self.team.halted = lambda: False                     # the user lifts it
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)

    def test_nothing_typed_while_going_down(self):
        (Path(self.d.name) / "down").write_text("now\n")
        self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "too late")
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])

    def test_working_session_waits(self):
        self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "later")
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])

    def test_mail_held_while_someone_types(self):
        self.herdr.screen = SCREEN_TYPED
        m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])
        self.assertEqual(self.store.get(m)["state"], "queued")
        self.assertTrue(self.team.state["a"]["draft_since"])
        self.herdr.screen = SCREEN_SUGGESTION                  # sent or cleared: only the suggestion is left
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        self.assertFalse(self.team.state["a"]["draft_since"])

    def test_ride_along_waits_for_real_mail(self):
        r = self.store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "patrol lines", ride=True)
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])               # never alone
        m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "real work")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        text = self.herdr.prompts[0][1]
        self.assertLess(text.index("real work"), text.index("patrol lines"))   # the reason for the wake first
        self.assertEqual({self.store.get(x)["state"] for x in (r, m)}, {"delivered"})

    def test_first_turn_seen_from_completed_turns(self):
        self.herdr.status["b"] = "absent"
        self.rt.start(self.team._sessions[1], self.team.state)
        self.herdr.status["b"] = "idle"           # its whole first turn ran between two polls
        self.herdr.completions = {"b": 1}
        self.rt.tick()
        self.assertTrue(self.team.state["b"]["first_turn_seen"])

    def test_mail_goes_in_the_first_prompt(self):
        self.herdr.status["b"] = "absent"
        m = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "start on this")
        self.rt.tick()
        self.assertEqual(self.team.launched[0], "b")
        self.assertIn("start on this", self.team.launched[1])
        self.assertEqual(self.store.get(m)["state"], "delivered")
        # it never came up: the mail goes back in the queue, and the next start carries it again
        self.team.state["b"]["starting_at"] -= 1000
        self.rt.tick()
        self.assertEqual(len([r for r in self.herdr.runs if r[0] == "p-b"]), 2)
        self.assertEqual(self.team.state["b"]["startup_mids"], [m])
        self.assertIn("start on this", self.team.launched[1])


    def test_refused_prompt_holds_every_message(self):
        self.herdr.refuse = "agent_blocked"
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        m2 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "y")
        self.rt.tick()
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2)}, {"held"})

    def test_single_message_reply_names_its_sender(self):
        self.store.add("general", "Kong", "REQUEST", "Coord-a", "a", "look")
        self.rt.tick()
        text = self.herdr.prompts[0][1]
        self.assertTrue(text.startswith("[codeteam] #"), text)
        self.assertIn("ANSWER Kong", text)

    def test_stop_types_nothing_into_a_subagent_view(self):
        """/exit typed into a subagent's view would reach that agent, not the session: stop sends no key and
        no /exit, and says it did not stop. With the keyboard left in the agent list on a shown `main`, stop
        sends Esc only to a session recorded idle or done (Esc interrupts a turn), and still types no /exit that call."""
        in_list = SCREEN_MAIN_VIEW.replace("  ⏺ main", "❯ ⏺ main")
        rows = [("subagent view", SCREEN_SUBAGENT_VIEW, "idle", []),
                ("main in the list, working", in_list, "working", []),
                ("main in the list, idle", in_list, "idle", ["esc"])]
        self.herdr.births["a"] = 1000.0
        for name, text, status, keys in rows:
            with self.subTest(name):
                self.herdr.keys.clear()
                self.herdr.prompts.clear()
                self.herdr.screen = text
                self.team.state = {"a": {"status": status}}
                owned(self.herdr, self.team.state, "a")     # its pane holds the process its start recorded
                self.assertFalse(self.rt.stop(self.team._sessions[0], self.team.state))
                self.assertEqual(self.herdr.keys, [("a", k) for k in keys])
                self.assertEqual(self.herdr.prompts, [])

    def test_hold_notifies_bob_only_with_mail_waiting(self):
        """A view or draft hold tells Bob only when real (not ride-along) mail is waiting, and then once."""
        self.team.draft_alert_min = 0
        a, b = self.team._sessions
        self.herdr.births.update(a=1000.0, b=1000.0)
        self.team.state = {"a": {}, "b": {}}
        owned(self.herdr, self.team.state, "a")             # each pane holds the process its start recorded
        owned(self.herdr, self.team.state, "b")
        self.herdr.screen = SCREEN_SUBAGENT_VIEW
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])              # no mail: nothing to tell Bob
        self.store.add("general", "codeteam", "NOTE", "Coord-a", "a", "patrol lines", ride=True)
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])              # a ride-along alone is not mail waiting
        m = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "held one")
        self.store.mark(m, "held", "agent_blocked")
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])              # held mail: leaving the view does not release it
        self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(len(self.herdr.notified), 1)          # once per episode
        self.assertIn("Coord-a", " ".join(self.herdr.notified[0]))
        # a draft: a fresh episode on b, which has no mail
        self.herdr.screen = SCREEN_TYPED
        self.assertFalse(self.rt.stop(b, self.team.state))
        self.assertEqual(len(self.herdr.notified), 1)
        # real mail for b arrives while its draft holds: Bob is told once
        self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "y")
        self.assertFalse(self.rt.stop(b, self.team.state))
        self.assertEqual(len(self.herdr.notified), 2)
        draft_note = " ".join(self.herdr.notified[1])
        self.assertIn("Coord-b", draft_note)
        self.assertIn("unsent text", draft_note)

    def test_a_held_view_is_read_again_each_tick(self):
        """A lane recorded as held in a subagent's view has its screen read each tick, mail or not, so the record clears."""
        self.team.state = {"a": {"view": "request-lead", "view_since": time.time() - 60}}
        self.herdr.screen = SCREEN_MAIN_VIEW
        self.rt.tick()
        self.assertIsNone(self.team.state["a"].get("view"))

    def test_a_held_draft_is_read_again_each_tick(self):
        """A lane recorded with a draft has its screen read each tick, mail or not, so the record clears when the draft goes."""
        self.team.state = {"a": {"draft_since": time.time() - 60}}
        self.herdr.screen = SCREEN_MAIN_VIEW
        self.rt.tick()
        self.assertFalse(self.team.state["a"].get("draft_since"))

    def test_pending_stop_screen_is_read_when_working(self):
        dialog = (
            "  Background work is running\n"
            "  The following will stop when you exit:\n\n"
            "  agent · request-lead …\n\n"
            "  ❯ 1. Exit and stop tasks\n"
            "    2. Move to background and exit\n"
            "    3. Stay\n\n"
            "  Enter to confirm · Esc to cancel\n"
        )
        self.herdr.status["a"] = "working"
        for name, screen in (("dialog", dialog), ("no dialog", SCREEN_MAIN_VIEW)):
            with self.subTest(name=name):
                now = time.time()
                self.team.state = {"a": {"stopping_at": now - 5, "exit_confirmed": False,
                                         "stop_reason": "sleep", "state_since": now - 60}}
                self.herdr.births["a"] = now - 60
                owned(self.herdr, self.team.state, "a")     # its stop passed the identity check
                self.herdr.keys.clear()
                self.herdr.screen = screen
                self.rt.tick()
                keys = [key for agent, key in self.herdr.keys if agent == "a"]
                rec = self.team.state["a"]
                if name == "dialog":
                    self.assertTrue(keys and keys[0] == "3", keys)
                    self.assertGreater(rec["bg_until"], now)
                    self.assertIsNone(rec["stopping_at"])
                    self.assertFalse(rec.get("draft_since"))
                else:
                    self.assertEqual(keys, [])
                    self.assertEqual(rec["stopping_at"], now - 5)

    def test_hold_clears_when_the_session_exits(self):
        """A session not running holds nothing: its view and draft records clear on every tick (a state file that
        already says absent too), and herdr's sidebar shows no hold for it."""
        t = time.time()
        self.herdr.status["a"] = "absent"                      # its pane is still there: the sidebar is updated
        self.team.state = {"a": {"status": "absent", "view": "request-lead", "view_since": t - 60,
                                 "view_alerted": True, "draft_since": t - 60, "draft_alerted": True}}
        self.rt.tick()
        rec = self.team.state["a"]
        for f in ("view", "view_since", "view_alerted", "draft_since", "draft_alerted"):
            self.assertFalse(rec.get(f), f)
        sent = [k for a, k in (self.herdr.metadata or []) if a and a[0] == "p-a"]
        self.assertTrue(sent)
        self.assertEqual(sent[-1]["tokens"]["hold"], "")

    def test_held_mail_waits_for_a_change(self):
        """Held mail is not prompted again tick after tick: it goes back to the queue when the session's
        herdr status changes (or it completes a turn)."""
        self.rt.tick()                                         # a's status is known (idle) before the mail
        m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.store.mark(m, "held", "agent_blocked")
        self.rt.tick()
        self.rt.tick()
        self.assertEqual(self.herdr.prompts, [])
        self.assertEqual(self.store.get(m)["state"], "held")
        self.herdr.status["a"] = "working"
        self.rt.tick()
        self.herdr.status["a"] = "idle"
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        self.assertEqual(self.store.get(m)["state"], "delivered")

    def episode_notes(self):
        """The NOTEs to the orchestrator that a prompt started no turn."""
        rows = self.store.db.execute("SELECT body FROM messages WHERE target='orc' AND kind='NOTE'").fetchall()
        return [r["body"] for r in rows if "could not get" in r["body"]]

    def no_turn_notes(self, mid):
        """The no-turn NOTEs that name message mid (one NOTE may name several: "#5 (REQUEST from Orc), #6 (...)")."""
        return [b for b in self.episode_notes() if f"#{mid} (" in b]

    def patch_clock(self):
        """Patch the loop's clock; the one-item list it returns is the time, which the test advances. It starts an
        hour ahead of the real clock, so mail the store stamps with real time is old enough to be prompted."""
        from unittest import mock
        from codeteam2 import scheduler
        clock = [time.time() + 3600]
        patcher = mock.patch.object(scheduler, "ts", lambda: clock[0])
        patcher.start()
        self.addCleanup(patcher.stop)
        return clock

    def stuck_bundle(self, clock, n=3):
        """n messages to a, delivered as one prompt that starts no turn (the fake herdr runs none) three times:
        the third no-turn prompt holds them and starts the episode. Returns their ids."""
        from codeteam2 import scheduler
        mids = [self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", f"task {i}") for i in range(n)]
        for _ in range(3):
            self.rt.tick()                                  # the bundle is prompted
            clock[0] += scheduler.TURN_GRACE_S
            self.rt.tick()                                  # no turn after the grace: put back, or held
        return mids

    def test_three_prompts_start_one_episode_with_one_note_and_one_notice(self):
        """Messages held after their third no-turn prompt: one NOTE to the orchestrator naming them all, one
        notice to Bob, and the session's episode starts."""
        s = self.team._sessions[0]
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        m2 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "y")
        for m in (m1, m2):
            for _ in range(3):
                self.store.mark(m, "delivered")
        self.rt.redeliver(s, [m1, m2], self.team.state)
        notes = self.episode_notes()
        self.assertEqual(len(notes), 1, notes)
        self.assertIn(f"#{m1} (", notes[0])
        self.assertIn(f"#{m2} (", notes[0])
        self.assertIn("three prompts started no turn", notes[0])
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2)}, {"held"})
        self.assertEqual(len(self.herdr.notified), 1)
        self.assertTrue(self.team.state["a"].get("no_turn"))

    def test_note_names_only_the_messages_it_newly_holds(self):
        """A message already named in an earlier episode is not named again: the next episode's NOTE names only
        the messages it newly holds."""
        clock = self.patch_clock()
        (m1,) = self.stuck_bundle(clock, n=1)
        self.herdr.status["a"] = "working"
        self.rt.tick()                                      # a status change ends the episode; m1 is queued again
        m2 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "second")
        self.store.mark(m1, "delivered")
        for _ in range(3):
            self.store.mark(m2, "delivered")
        self.rt.redeliver(self.team._sessions[0], [m1, m2], self.team.state)
        notes = self.episode_notes()
        self.assertEqual(len(notes), 2, notes)
        self.assertIn(f"#{m2} (", notes[1])
        self.assertNotIn(f"#{m1} (", notes[1])
        self.assertEqual(len(self.herdr.notified), 2)

    def test_episode_of_already_named_messages_is_silent(self):
        """Messages already named in an earlier episode start a new episode with no NOTE and no notice to Bob."""
        clock = self.patch_clock()
        (m1,) = self.stuck_bundle(clock, n=1)
        self.assertEqual(len(self.herdr.notified), 1)       # the first episode told Bob once
        self.herdr.status["a"] = "working"
        self.rt.tick()
        self.store.mark(m1, "delivered")
        self.rt.redeliver(self.team._sessions[0], [m1], self.team.state)
        self.assertEqual(self.store.get(m1)["state"], "held")
        self.assertEqual(len(self.episode_notes()), 1)
        self.assertEqual(len(self.herdr.notified), 1)
        self.assertTrue(self.team.state["a"].get("no_turn"))

    def test_orchestrator_is_notified_without_a_note_to_itself(self):
        """The orchestrator's own held prompt tells Bob once, and no NOTE goes to the orchestrator about itself."""
        s = SimpleNamespace(key="orc", display="Orc-Fake", agent="orc", kind="staff")
        m = self.store.add("general", "Coord-a", "REQUEST", "Orc-Fake", "orc", "x")
        for _ in range(3):
            self.store.mark(m, "delivered")
        self.rt.redeliver(s, [m], self.team.state)
        self.assertEqual(len(self.herdr.notified), 1)
        self.assertEqual(self.episode_notes(), [])
        self.assertEqual(self.store.get(m)["state"], "held")
        self.assertTrue(self.team.state["orc"].get("no_turn"))

    def test_no_episode_unless_a_message_is_held(self):
        """A message under three tries is put back, and a dropped one (or one whose row changed after it was read)
        is left alone: none of them starts an episode, a NOTE or a notice."""
        from unittest import mock
        s = self.team._sessions[0]
        young = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "young")
        self.store.mark(young, "delivered")
        dropped = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "dropped")
        for _ in range(3):
            self.store.mark(dropped, "delivered")
        self.store.mark(dropped, "dropped")
        self.rt.redeliver(s, [young, dropped], self.team.state)
        self.assertEqual(self.store.get(young)["state"], "queued")
        self.assertEqual(self.store.get(dropped)["state"], "dropped")
        raced = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "raced")
        for _ in range(3):
            self.store.mark(raced, "delivered")
        stale = self.store.get(raced)                       # read as delivered ...
        self.store.mark(raced, "dropped")                   # ... then dropped before redeliver writes
        with mock.patch.object(self.store, "get", lambda mid, row=stale: row):
            self.rt.redeliver(s, [raced], self.team.state)
        self.assertEqual(self.store.get(raced)["state"], "dropped")
        self.assertFalse(self.team.state["a"].get("no_turn"))
        self.assertEqual(self.herdr.notified, [])
        self.assertEqual(self.episode_notes(), [])

    def test_held_recipient_gets_no_delivery_until_a_change(self):
        """While its episode lasts nothing is prompted to the session, whatever mail arrives: the new mail waits
        queued and the held mail stays in the store."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = [self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", f"later {i}") for i in (1, 2)]
        for _ in range(3):
            clock[0] += 60
            self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"held"})
        self.assertEqual({self.store.get(m)["state"] for m in new}, {"queued"})
        self.assertEqual({m["id"] for m in self.store.pending("a", held=True)}, set(mids + new))

    def test_one_note_and_one_notice_across_many_ticks_and_messages(self):
        """Three held messages and two more arriving during the episode, over ten ticks: one NOTE to the
        orchestrator and one notice to Bob in all."""
        clock = self.patch_clock()
        self.stuck_bundle(clock)
        for i in (1, 2):
            self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", f"later {i}")
        for _ in range(10):
            clock[0] += 60
            self.rt.tick()
        self.assertEqual(len(self.episode_notes()), 1, self.episode_notes())
        self.assertEqual(len(self.herdr.notified), 1)

    def test_episode_ends_when_the_loop_restarts(self):
        """A loop restart is a new Runtime's first sighting of the session: the episode ends, the held mail is
        released, and it is prompted."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        restarted = Runtime(self.team, log=lambda *_: None, herdr=self.herdr, store=self.store)
        restarted.workspace = lambda create=True: "w1"
        restarted.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_episode_ends_on_a_herdr_status_change(self):
        """A change in the session's herdr status ends the episode: the held mail is released, and prompted once
        the session is ready again."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.herdr.status["a"] = "working"
        self.rt.tick()
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"queued"})
        self.herdr.status["a"] = "idle"
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_episode_ends_on_a_completed_turn(self):
        """A turn completing on the session's terminal ends the episode: the held mail is released and prompted."""
        self.herdr.completions = {"a": 0}
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.herdr.completions = {"a": 1}
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_episode_ends_when_the_state_change_seq_moves(self):
        """herdr's state_change_seq moving from its value at the episode's start ends the episode."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.herdr.seqs["a"] = 2
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_a_seq_unknown_at_the_start_does_not_end_the_episode(self):
        """The state_change_seq comparison runs only when both values are known: an episode that began with no
        seq is not ended by a seq that shows up later."""
        self.herdr.seqs["a"] = None
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.herdr.seqs["a"] = 5
        self.rt.tick()
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"held"})
        self.assertEqual(self.store.get(new)["state"], "queued")

    def test_episode_ends_on_a_codeteam_prompt_later_in_the_transcript(self):
        """A [codeteam] prompt written to the session's transcript after the episode began, here one wrapped as
        Claude Code wraps it, ends the episode. The held message whose header that prompt carries exactly (#1
        REQUEST from Orc to Coord-a) has run and is settled; the others (#2's header there names another kind
        and sender) are released and prompted with the mail that waited queued."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        self.assertEqual(mids, [1, 2, 3])                   # WRAPPED_PROMPT contains headers for ids 1 and 2
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        attempts = self.store.get(mids[0])["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", WRAPPED_PROMPT)], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual(self.prompt_ids(self.herdr.prompts[3][1]), [mids[1], mids[2], new])
        self.assertEqual(self.store.get(mids[0])["attempts"], attempts)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_episode_ends_on_a_turn_ending_in_the_transcript(self):
        """A session herdr keeps at working (a background lead) can still run turns of its own, here one a task
        notification started: a turn ending in its transcript after the episode began ends the episode and its
        held mail is prompted (Coord-CorpusKit, 2026-11-12: a turn at 16:01Z left its mail held). The turn that
        ended before the episode does not."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"held"})
        later = dt.datetime.fromtimestamp(clock[0] + 5, dt.timezone.utc).isoformat().replace("+00:00", "Z")
        _jsonl(path, [_record("user", later, "<task-notification> lead done"),
                      _record("system", later, subtype="turn_duration")], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"delivered"})
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_a_delivered_compact_is_not_typed_again_within_its_grace(self):
        """deliver marks a /compact runtime command as compacting: it is not put back after TURN_GRACE_S, so it
        is typed once, and the resume line queued behind it waits; other mail is not compacting."""
        from codeteam2 import scheduler
        clock = self.patch_clock()
        c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a",
                           "/compact Keep the Refocus report and the handoff above verbatim as the working state.")
        resume = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "Compaction done. Carry on.")
        self.rt.tick()
        self.assertEqual([t for _, t in self.herdr.prompts], [self.store.get(c)["body"]])
        self.assertTrue(self.team.state["a"]["compacting"])
        clock[0] += scheduler.TURN_GRACE_S
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        self.assertEqual(self.store.get(c)["state"], "delivered")
        self.assertEqual(self.store.get(resume)["state"], "queued")
        clock[0] += scheduler.COMPACT_GRACE_S
        self.rt.tick()
        self.assertEqual(self.store.get(c)["state"], "queued")    # no compaction seen in all that time: put back
        mail = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.store.mark(c, "dropped")
        self.store.mark(resume, "dropped")
        self.rt.tick()
        self.assertEqual(self.store.get(mail)["state"], "delivered")
        self.assertFalse(self.team.state["a"]["compacting"])

    def test_a_slash_command_typed_into_an_idle_session_ran_when_its_transcript_says_so(self):
        """A runtime slash command such as /mcp reconnect starts no turn: herdr keeps the session idle and its
        state_change_seq still, and Claude Code writes the command and its output to the transcript at once. A
        typed record after the delivery is the command running: the message stays delivered, is not typed again,
        opens no no-turn episode and the session's next mail is prompted (Orc-Moot #4385, Orc-Codeteam-jj #4384:
        the /mcp reconnect broadcast of 2026-11-14 held the mail of 58 sessions in five teams at 21:4x; DECISIONS 493)."""
        from codeteam2 import scheduler
        path = self.episode_transcript()
        clock = self.patch_clock()
        cmd = "/mcp reconnect plugin:mootx01:memory"
        c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", cmd)
        self.rt.tick()
        self.assertEqual([t for _, t in self.herdr.prompts], [cmd])
        ran = dt.datetime.fromtimestamp(clock[0] + 1, dt.timezone.utc).isoformat().replace("+00:00", "Z")
        _jsonl(path, [_record("user", ran, "<local-command-caveat>The command below was run directly in Claude "
                              "Code</local-command-caveat>", isMeta=True),
                      _record("user", ran, "<command-name>/mcp</command-name>\n<command-message>mcp</command-message>"
                              "\n<command-args>reconnect plugin:mootx01:memory</command-args>"),
                      _record("user", ran, "<local-command-stdout>Successfully reconnected to plugin:mootx01:memory"
                              "</local-command-stdout>")], mode="a")
        for _ in range(3):
            clock[0] += scheduler.TURN_GRACE_S
            self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 1)
        self.assertEqual(self.store.get(c)["state"], "delivered")
        self.assertFalse(self.team.state["a"].get("awaiting_turn"))
        self.assertFalse(self.team.state["a"].get("no_turn"))
        self.assertEqual(self.episode_notes(), [])
        mail = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.rt.tick()
        self.assertEqual(self.store.get(mail)["state"], "delivered")

    def test_a_slash_command_with_nothing_in_the_idle_transcript_is_put_back(self):
        """The same command with no typed record after its delivery (only the earlier prompt's) did not run: it
        is put back after the grace, as any prompt that started no turn."""
        from codeteam2 import scheduler
        self.episode_transcript()
        clock = self.patch_clock()
        c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/mcp reconnect plugin:mootx01:memory")
        self.rt.tick()
        clock[0] += scheduler.TURN_GRACE_S
        self.rt.tick()
        self.assertEqual(self.store.get(c)["state"], "queued")

    def episode_transcript(self):
        """A transcript for session a whose last [codeteam] prompt ran before the episode; its path."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", "[codeteam] #1 an earlier prompt"),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        self.team.state["a"] = {"sid": "s-a", "transcript": str(path)}
        seed_owned(self.herdr, self.team)
        return path

    @staticmethod
    def prompt_ids(text):
        """The message ids a prompt's headers name, in order."""
        import re
        return [int(i) for i in re.findall(r"(?:^|\[codeteam\] )#(\d+) \w+ from \S+ to \S+:", text, re.M)]

    def test_prompt_that_ran_settles_its_held_mail(self):
        """The bundle's own prompt shows up in the transcript after the episode began (Claude Code had queued it
        and then ran it): its held messages are delivered with their attempts as they were and are not prompted
        again; another held message of the session, which that prompt does not carry, is released and prompted."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        ran = self.herdr.prompts[-1][1]
        extra = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "not in that prompt")
        self.store.mark(extra, "held", "agent_blocked")
        attempts = {m: self.store.get(m)["attempts"] for m in mids}
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        n = len(self.herdr.prompts)
        self.rt.tick()
        from codeteam2 import scheduler
        clock[0] += scheduler.TURN_GRACE_S
        self.rt.tick()
        self.assertEqual({m: self.store.get(m)["state"] for m in mids}, {m: "delivered" for m in mids})
        self.assertEqual({m: self.store.get(m)["attempts"] for m in mids}, attempts)
        later = [i for _, text in self.herdr.prompts[n:] for i in self.prompt_ids(text)]
        self.assertFalse(set(mids) & set(later), later)
        self.assertIn(extra, later)
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_an_id_quoted_in_a_body_is_not_settled(self):
        """Only a header at a line start or right after "[codeteam] " names a message: held X's body quoting
        held Y's header mid-line leaves Y to be released and prompted, while X is settled."""
        path = self.episode_transcript()
        s = self.team._sessions[0]
        self.rt.tick()                                      # a is seen: the next tick is no loop start
        y = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "the earlier ask")
        x = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a",
                           f"re #{y} REQUEST from Orc to Coord-a: done as asked")
        self.store.mark(y, "held", "agent_blocked")
        for _ in range(3):
            self.store.mark(x, "delivered")
        self.rt.redeliver(s, [x], self.team.state)
        self.assertEqual({self.store.get(m)["state"] for m in (x, y)}, {"held"})
        attempts = self.store.get(x)["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", self.rt.message_text(s, self.store.get(x)))],
               mode="a")
        n = len(self.herdr.prompts)
        self.rt.tick()
        self.assertEqual(self.store.get(x)["state"], "delivered")
        self.assertEqual(self.store.get(x)["attempts"], attempts)
        self.assertEqual([i for _, text in self.herdr.prompts[n:] for i in self.prompt_ids(text)], [y])
        self.assertEqual(self.store.get(y)["state"], "delivered")

    def test_a_header_with_another_kind_or_sender_is_not_settled(self):
        """A header names a held row only when id, kind, sender and recipient all match it: in the prompt that
        ran, #1's header matches and #1 is settled; #2's names another kind and #3's another sender, so those
        two are released and prompted."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        m1, m2, m3 = self.stuck_bundle(clock)
        ran = (self.herdr.prompts[-1][1]
               .replace(f"#{m2} REQUEST from Orc to Coord-a:", f"#{m2} NOTE from Orc to Coord-a:")
               .replace(f"#{m3} REQUEST from Orc to Coord-a:", f"#{m3} REQUEST from Kong to Coord-a:"))
        self.assertEqual(self.prompt_ids(ran), [m1, m2, m3])
        attempts = self.store.get(m1)["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        n = len(self.herdr.prompts)
        self.rt.tick()
        self.assertEqual(self.store.get(m1)["attempts"], attempts)
        self.assertEqual([i for _, text in self.herdr.prompts[n:] for i in self.prompt_ids(text)], [m2, m3])
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2, m3)}, {"delivered"})

    def test_a_single_message_prompt_that_ran_settles_it(self):
        """The one-message prompt shape, "[codeteam] #N KIND from S to R:", names its message: it is settled
        and nothing is prompted."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        (m,) = self.stuck_bundle(clock, n=1)
        ran = self.herdr.prompts[-1][1]
        self.assertTrue(ran.startswith(f"[codeteam] #{m} REQUEST from Orc to Coord-a:\n"), ran)
        attempts = self.store.get(m)["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 3)
        self.assertEqual(self.store.get(m)["state"], "delivered")
        self.assertEqual(self.store.get(m)["attempts"], attempts)
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_a_status_change_releases_all_held_mail_whatever_the_transcript(self):
        """A herdr status change is checked before the transcript: it ends the episode and releases every held
        message, those the transcript's later prompt names too, and all are prompted once the session is ready."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", self.herdr.prompts[-1][1])], mode="a")
        self.herdr.status["a"] = "working"
        self.rt.tick()
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"queued"})
        self.herdr.status["a"] = "idle"
        self.rt.tick()
        self.assertEqual(len(self.herdr.prompts), 4)
        self.assertEqual(self.prompt_ids(self.herdr.prompts[3][1]), mids)

    def test_redeliver_does_not_resurrect_a_drop_after_its_read(self):
        """redeliver reads the row as delivered, then another process drops it before redeliver writes:
        the drop holds, and orc gets no NOTE."""
        from unittest import mock
        s = self.team._sessions[0]
        for attempts in (1, 3):
            m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
            for _ in range(attempts):
                self.store.mark(m, "delivered")
            stale = self.store.get(m)
            self.store.mark(m, "dropped")
            with mock.patch.object(self.store, "get", lambda mid, row=stale: row):
                self.rt.redeliver(s, [m], {"a": {"last_mids": [m], "awaiting_turn": True}})
            self.assertEqual(self.store.get(m)["state"], "dropped", attempts)
            self.assertEqual(self.no_turn_notes(m), [], attempts)

    def test_held_mail_released_when_the_loop_starts(self):
        """A loop start is a change: held mail for a lane that stays absent gets one more chance, and the
        lane is started with it, instead of waiting for a status change that never comes."""
        self.herdr.status["b"] = "absent"
        m = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "held before the restart")
        self.store.mark(m, "held", "agent_blocked")
        self.rt.tick()
        self.assertIsNotNone(self.team.launched)
        self.assertEqual(self.team.launched[0], "b")
        self.assertIn("held before the restart", self.team.launched[1])
        self.assertEqual(self.store.get(m)["state"], "delivered")

    def test_loop_start_release_retried_after_it_fails(self):
        """A loop-start release that raises (sqlite "database is locked") does not mark the session seen:
        the next tick of the same Runtime releases the held mail and starts the absent lane with it."""
        import sqlite3
        from unittest import mock
        self.herdr.status["b"] = "absent"
        m = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "held across a locked release")
        self.store.mark(m, "held", "agent_blocked")
        real, failed = self.store.release, []

        def release(k, why):
            if k == "b" and not failed:
                failed.append(k)
                raise sqlite3.OperationalError("database is locked")
            return real(k, why)
        with mock.patch.object(self.store, "release", release):
            with self.assertRaises(sqlite3.OperationalError):
                self.rt.tick()
            self.assertEqual(self.store.get(m)["state"], "held")
            self.rt.tick()
        self.assertEqual(failed, ["b"])
        self.assertIsNotNone(self.team.launched)
        self.assertEqual(self.team.launched[0], "b")
        self.assertIn("held across a locked release", self.team.launched[1])
        self.assertEqual(self.store.get(m)["state"], "delivered")


@pytest.mark.parametrize("main, ended, draft, pills, guard, clear_draft_at, keys, delivered, raised", [
    ("idle", False, False, 0, True, None, ["down", "up", "enter", "esc"], True, False),
    ("working", True, False, 0, True, None, ["down", "up", "enter", "esc"], True, False),
    ("working", False, False, 0, True, None, [], False, False),
    ("idle", False, True, 0, True, None, [], False, False),
    ("idle", False, False, 99, True, None, ["down"] * 8, False, True),
    ("idle", False, False, 1, True, None, ["down", "down", "enter", "esc"], True, False),
    ("idle", False, True, 0, True, 3, ["down", "up", "enter", "esc"], True, False),
    ("idle", False, True, 0, False, None, [], False, False),
], ids=["idle-main-gets-its-mail", "main-between-turns-gets-its-mail", "busy-main-holds-it",
        "drafted-view-holds-its-mail", "walk-cap-raises-once", "one-pill-delivers",
        "cleared-draft-resumes", "draft-holds-with-guard-disabled"])
def test_mail_reaches_main_behind_an_agent_view(tmp_path, main, ended, draft, pills, guard, clear_draft_at,
                                                 keys, delivered, raised):
    """Walk an idle or between-turns main out of a subagent view before delivering its mail.

    A busy main or drafted view holds; clearing a draft resumes the walk. Footer pills add steps, and a walk
    that cannot reach main stops at eight keys and raises one NOTE to the orchestrator, even on later ticks.
    """
    team = FakeTeam(tmp_path, ["a"])
    team.typing_guard = guard
    if ended:
        path = tmp_path / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", "look at this"),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        team.state["a"] = {"sid": "s-a", "transcript": str(path)}
    herdr = FakeHerdr({"a": main})
    seed_owned(herdr, team)
    herdr.pane = AgentListPane(pills=pills)
    if draft:
        herdr.pane.base = SCREEN_DRAFTED_SUBAGENT_VIEW
    herdr.screen = herdr.pane.screen()
    store = Store(tmp_path / "m.db")
    rt = Runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    m = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "for the session, not its lead")
    for tick in range(12):
        if tick == clear_draft_at:
            assert herdr.keys == []
            assert herdr.prompts == []
            assert (store.get(m)["state"], store.get(m)["attempts"]) == ("queued", 0)
            herdr.pane.base = SCREEN_SUBAGENT_VIEW
            herdr.screen = herdr.pane.screen()
        in_view = herdr.pane.base in (SCREEN_SUBAGENT_VIEW, SCREEN_DRAFTED_SUBAGENT_VIEW)
        rt.tick()
        if in_view:
            assert herdr.prompts == []
    notices = [(r["channel"], r["sender"], r["kind"], r["recipient"], r["target"])
               for r in store.recent() if r["target"] == "orc"]
    assert (herdr.keys, notices) == (
        [("a", k) for k in keys],
        [("general", "codeteam", "NOTE", team.t.orc_name(), "orc")] if raised else [],
    )
    if delivered:
        assert [(agent, "for the session, not its lead" in text) for agent, text in herdr.prompts] == [("a", True)]
        assert store.get(m)["state"] == "delivered"
    else:
        assert herdr.prompts == []
        assert (store.get(m)["state"], store.get(m)["attempts"]) == ("queued", 0)
    store.db.close()


@pytest.mark.parametrize("status, age, dialog, prompts, first_key, included, excluded, reason, bg", [
    pytest.param("working", 60, False, [], None, "restarted", "/exit sent", None, False,
                 id="recent-restart-forced"),
    pytest.param("working", 400, False, [("extract", "/exit")], None, "/exit sent", None, "asked", False,
                 id="restart-window-passed-forced"),
    pytest.param("idle", None, True, [], "1", "ends with its background work", "left running", "asked", False,
                 id="forced-dialog-exit-and-stop"),
])
def test_real_cmd_sleep(exit_dialog_setup, capsys, status, age, dialog, prompts, first_key, included, excluded,
                        reason, bg):
    setup = exit_dialog_setup
    now = time.time()
    rec = {"state_since": now - 120} if dialog else {"starting_at": now - age}
    setup.herdr.births["extract"] = now - 400
    owned(setup.herdr, {"extract": rec}, "extract")         # its pane holds the process its start recorded
    setup.team._write_state({"extract": rec})
    setup.herdr.status["extract"] = status
    if dialog:
        setup.herdr.pane = ExitDialogPane(1, "close")
        setup.herdr.screen = setup.herdr.pane.screen()
    cli.cmd_sleep(setup.team, setup.rt, SimpleNamespace(name="Coord-extract", force=True))
    out = capsys.readouterr().out
    saved = setup.team.load_state()["extract"]
    assert setup.herdr.prompts == prompts
    assert setup.herdr.keys == ([("extract", first_key)] if first_key else [])
    assert included in out
    if excluded:
        assert excluded not in out
    if reason:
        assert saved["stop_reason"] == reason
    if bg:
        assert saved["bg_until"] > now
    else:
        assert not saved.get("bg_until")


_CANCELLED = "exit cancelled, left for a person"
_DROPPED = {"stopping_at": None}
_PENDING = {"stop_reason": "asked", "stopping_at": NOW}
_UNSTOPPED = {"stopping_at": None, "stop_reason": None, "exit_confirmed": None}


@pytest.mark.parametrize("selected, mode, fails, reads, stopped, keys, fields, log", [
    pytest.param(1, "close", None, [], True, [("extract", "1")], _PENDING, None, id="dialog-exit-and-stop"),
    pytest.param(2, "unchanged", None, [], False, [("extract", "1"), ("extract", "esc")], _DROPPED, _CANCELLED,
                 id="exit-not-selected-dropped"),
    pytest.param(1, "unchanged", "read", [], False, [("extract", "1")], _DROPPED, _CANCELLED,
                 id="read-after-exit-fails-dropped"),
    pytest.param(1, "unchanged", "enter", [], False, [("extract", "1")], _DROPPED, _CANCELLED,
                 id="enter-after-exit-fails-dropped"),
    # screen_hold's read shows the dialog, confirm_exit's read right after does not: no /exit stands behind
    # the forced record, so the stop fields go back as they were.
    pytest.param(1, "close", None, ["❯ "], False, [], _UNSTOPPED, "left for a person",
                 id="dialog-gone-on-confirm-restored"),
])
def test_real_stop_forced(exit_dialog_setup, monkeypatch, selected, mode, fails, reads, stopped, keys, fields,
                          log):
    setup = exit_dialog_setup
    setup.team._write_state({"extract": {"state_since": NOW - 120}})
    st = setup.team.load_state()
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, st, "extract")                       # its pane holds the process its start recorded
    setup.herdr.status["extract"] = "idle"
    setup.herdr.pane = ExitDialogPane(selected, mode)
    setup.herdr.screen = setup.herdr.pane.screen()
    setup.herdr.fail_after_1 = fails
    setup.herdr.reads = list(reads)
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    assert setup.rt.stop(setup.session, st) is stopped
    assert setup.herdr.keys == keys
    assert setup.herdr.prompts == []
    assert "bg_until" not in st["extract"]
    assert {k: st["extract"].get(k) for k in fields} == fields
    if log:
        assert any(log in line for line in setup.logs)


def test_real_cmd_down(exit_dialog_setup, monkeypatch):
    """down's forced /exit is recorded in the team's state on disk."""
    setup = exit_dialog_setup
    st = {"extract": {"state_since": NOW - 120}}
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, st, "extract")                       # its pane holds the process its start recorded
    setup.team._write_state(st)
    setup.herdr.screen = "❯ "
    monkeypatch.setattr(time, "sleep", lambda _: None)
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    cli.cmd_down(setup.team, setup.rt, SimpleNamespace(close=False))
    saved = setup.team.load_state()["extract"]
    assert setup.herdr.prompts == [("extract", "/exit")]
    assert (saved.get("stop_reason"), saved.get("stopping_at")) == ("asked", NOW)


@pytest.mark.parametrize("selected, mode, reason, reads, holds, keys, bg", [
    pytest.param(2, "close", "sleep", 1, ["exit dialog"], ["3"], True, id="move-to-background-selected"),
    pytest.param(None, None, "sleep", 1, [None], [], False, id="phrases-in-conversation"),
    pytest.param(1, "unchanged", "asked", 2, ["exit dialog", "exit dialog"], ["1", "enter"], False,
                 id="asked-answered-once"),
])
def test_real_screen_hold_exit_dialog(exit_dialog_setup, monkeypatch, selected, mode, reason, reads, holds, keys, bg):
    setup = exit_dialog_setup
    rec = {"stop_reason": reason, "stopping_at": NOW - 1, "exit_confirmed": False, "state_since": NOW - 120}
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, {"extract": rec}, "extract")         # its stop passed the identity check
    setup.team._write_state({"extract": rec})
    st = setup.team.load_state()
    if selected:
        setup.herdr.pane = ExitDialogPane(selected, mode)
        setup.herdr.screen = setup.herdr.pane.screen()
    else:
        setup.herdr.screen = ("A previous dialog looked like this:\n```\nBackground work is running\n"
                              "❯ 1. Exit and stop tasks\nEnter to confirm · Esc to cancel\n```\n"
                              "That was a quote, not a live dialog.\n────────────────────────────────\n"
                              "❯\n────────────────────────────────\n")
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    assert [setup.rt.screen_hold(setup.session, st) for _ in range(reads)] == holds
    assert setup.herdr.keys == [("extract", key) for key in keys]
    rec = st["extract"]
    if bg:
        assert rec["bg_until"] == NOW + 600
        assert setup.logs == ["exit Coord-extract cancelled: background work is running; left alone for 10 min"]
    else:
        assert "bg_until" not in rec
        assert not any("cancelled" in line for line in setup.logs)
    assert not rec.get("draft_since")


@pytest.mark.parametrize("mode, reason, late, keys, fields", [
    pytest.param("close", "asked", False, ["1"], {}, id="asked-close"),
    pytest.param("unchanged", "asked", False, ["1", "enter"], {}, id="asked-unchanged-selected"),
    pytest.param("close", "asked", True, ["1"], {"stopping_at": NOW - 1}, id="asked-dialog-after-confirm"),
    pytest.param("close", "sleep", True, ["3"], {"bg_until": NOW + 600}, id="sleep-dialog-after-confirm"),
])
def test_real_confirm_exit(exit_dialog_setup, monkeypatch, mode, reason, late, keys, fields):
    """late: confirm_exit reads a plain screen, then the dialog shows and screen_hold reads it in the same
    blocked episode."""
    setup = exit_dialog_setup
    state = {"extract": {"stop_reason": reason, "stopping_at": NOW - 1, "exit_confirmed": False,
                         "state_since": NOW - 120}}
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, state, "extract")                    # its stop passed the identity check
    setup.team._write_state(state)
    st = setup.team.load_state()
    monkeypatch.setattr(scheduler, "ts", lambda: NOW)
    pane = ExitDialogPane(1, mode)
    setup.herdr.screen = "❯ " if late else pane.screen()
    setup.herdr.pane = None if late else pane
    setup.rt.confirm_exit(setup.session, st)
    if late:
        assert setup.herdr.keys == []
        setup.herdr.pane, setup.herdr.screen = pane, pane.screen()
        assert setup.rt.screen_hold(setup.session, st) == "exit dialog"
    assert setup.herdr.keys == [("extract", key) for key in keys]
    assert {k: st["extract"].get(k) for k in fields} == fields


class StoreRecentTests(unittest.TestCase):
    def test_recent_matches_unicode_sender_case(self):
        cases = [  # (stored sender, stored target, query target, expected ids)
            ("coord-équipe", "other", "Coord-Équipe", [1]),
            ("Orc", "coord-équipe", "Coord-Équipe", []),
            ("Orc", "other", "OTHER", []),
        ]
        for sender, stored, target, expected in cases:
            with self.subTest(sender=sender, stored=stored, target=target):
                with real_store() as store:
                    store.add("general", sender, "NOTE", stored, stored, "message")
                    self.assertEqual([row["id"] for row in store.recent(target=target, limit=20)], expected)
