# codechi:test rit
"""Scheduler ticks, sleep and exit dialogs with scripted panes and in-memory mail and state."""
import unittest
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.model.mail import RUNTIME  # noqa: E402
from dan.scheduler.runtime import Runtime
from dan.scheduler.constants import COMPACT_GRACE_S, TURN_GRACE_S
from dan.seat.seat_labels import seat_labels
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import (  # noqa: E402
    NOW,
    SCREEN_DRAFTED_SUBAGENT_VIEW,
    SCREEN_MAIN_VIEW,
    SCREEN_PERMISSION,
    SCREEN_SUBAGENT_VIEW,
    WRAPPED_PROMPT,
    AgentListPane,
    ExitDialogPane,
    FakeHerdr,
    FakeTeam,
    _jsonl,
    _record,
    seat_run,
    make_runtime,
    owned,
    seed_owned,
)

KEYS = {"down": "down", "up": "up", "\r": "enter", "\x1b": "esc"}


def show(terminals, address, screen):
    terminals.set_screen(address, "")
    terminals.write(address, screen)


@pytest.mark.parametrize("source, stopped, ended_at", [
    ("missed", True, None), ("missed", False, None), ("event", True, None), ("event", False, None),
    ("missed", True, 2.0), ("event", True, 2.0),
], ids=["missed-loop-stopped", "missed-exited-on-own", "event-loop-stopped", "event-exited-on-own",
        "missed-loop-stopped-run-ended", "event-loop-stopped-run-ended"])
def test_finished_terminal_removed_after_loop_stop(tmp_path, source, stopped, ended_at):
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "absent"})
    seed_owned(herdr, team)
    terminals = FakeTerminals()
    session = team.session("a")
    address = terminals.run("a", str(tmp_path), ["claude"],
                            labels=seat_labels(team.product, session.agent)).address
    team.state["a"].update(seat_run(address), status="idle", stopping_at=1 if stopped else None,
                           turn=0, ended_at=ended_at)
    stream = terminals.events(labels=seat_labels(team.product, session.agent))
    terminals.exit(address, 0)
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, terminals=terminals)
    if source == "event":
        rt.watch_events(team.state, list(stream))
    else:
        rt.tick()
    if stopped:
        with pytest.raises(TerminalError) as exc:
            terminals.get(address)
        assert exc.value.kind == "not_found"
    else:
        assert terminals.get(address).state == "finished"
    assert herdr.closed == []


@pytest.mark.parametrize("kind", ["permission", "question"])
def test_alert_blocked_kind(tmp_path, kind):
    team = FakeTeam(tmp_path, ["a"])
    session = team.session("a")
    herdr = FakeHerdr({"a": "blocked"})
    terminals = FakeTerminals()
    address = terminals.run("a", str(tmp_path), ["claude"],
                            labels=seat_labels(team.product, session.agent)).address
    terminals.report(address, "blocked", kind=kind)
    state = {"a": seat_run(address)}
    store = loop.FakeStore()
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store, terminals=terminals)
    rt.alert(session, 3, state)
    assert len(herdr.notified) == 1
    assert kind in " ".join(herdr.notified[0])
    assert ("question" if kind == "permission" else "permission") not in " ".join(herdr.notified[0])
    notes = store.pending("orc")
    assert len(notes) == 1
    assert notes[0]["kind"] == "NOTE"
    assert kind in notes[0]["body"]
    assert ("question" if kind == "permission" else "permission") not in notes[0]["body"]


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.team = FakeTeam(loop.root, ["a", "b"])
        self.team.data = SimpleNamespace(root=self.team.dir, manifest=self.team.t.m, assistants={})
        self.team.team_json = dict
        self.herdr = FakeHerdr({"a": "idle", "b": "working"})
        seed_owned(self.herdr, self.team)
        self.store = loop.FakeMailStore(loop.clock)
        self.rt = make_runtime(self.team, log=lambda *_: None, herdr=self.herdr, store=self.store,
                               terminals=FakeTerminals(on_input=self.on_input))
        self.terminals = self.rt.terminals
        self.sent = []
        self.starts_turns = True
        self.address = {s.key: put_seat(self.rt, s, s.key) for s in self.team.sessions()}
        self.report("a", "idle")
        self.report("b", "working")

    def report(self, key, state):
        self.terminals.report(self.address[key], state)

    def on_input(self, address, text):
        self.sent.append((address, text))
        if self.starts_turns:
            self.terminals.report(address, "working")

    @property
    def prompts(self):
        return [(address, text.removesuffix("\r")) for address, text in self.sent]

    def answer_started_without_status(self):
        """Each send answers that a turn started, and no status event of that turn follows."""
        self.starts_turns = False
        send = self.terminals.send
        self.terminals.send = lambda *args, **kwargs: replace(send(*args, **kwargs), started=True)

    def test_burst_is_one_prompt(self):
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first thing")
        m2 = self.store.add("a", "Kong", "NOTE", "Coord-a", "a", "second thing")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)
        address, text = self.prompts[0]
        self.assertEqual(address, self.address["a"])
        self.assertTrue(text.startswith("[codeteam] 2 messages"), text)
        self.assertIn("first thing", text)
        self.assertIn("second thing", text)
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2)}, {"delivered"})
        self.assertEqual(self.team.state["a"]["last_mids"], [m1, m2])
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)

    def test_nothing_started_or_typed_while_halted(self):
        self.team.halted = lambda: True
        self.terminals.exit(self.address["b"], 0)
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "waits")
        self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "waits too")
        self.rt.tick()
        self.assertEqual(self.prompts, [])
        self.assertIsNone(self.team.launched)
        self.assertEqual(self.store.get(m1)["state"], "queued")
        self.team.halted = lambda: False
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)

    def test_nothing_typed_while_going_down(self):
        loop.write(loop.root / "down", "now\n")
        self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "too late")
        self.rt.tick()
        self.assertEqual(self.prompts, [])

    def test_working_session_waits(self):
        self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "later")
        self.rt.tick()
        self.assertEqual(self.prompts, [])

    def test_ride_along_waits_for_real_mail(self):
        r = self.store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "patrol lines", ride=True)
        self.rt.tick()
        self.assertEqual(self.prompts, [])
        m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "real work")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)
        text = self.prompts[0][1]
        self.assertLess(text.index("real work"), text.index("patrol lines"))
        self.assertEqual({self.store.get(x)["state"] for x in (r, m)}, {"delivered"})

    def test_first_turn_seen_from_completed_turns(self):
        self.terminals.exit(self.address["b"], 0)
        self.assertTrue(self.rt.start(self.team._sessions[1], self.team.state))
        self.address["b"] = self.team.state["b"]["address"]
        self.rt.tick()
        self.assertFalse(self.team.state["b"]["first_turn_seen"])
        self.report("b", "working")
        self.report("b", "idle")
        self.rt.tick()
        self.assertTrue(self.team.state["b"]["first_turn_seen"])

    def test_mail_goes_in_the_first_prompt(self):
        self.team.session("b").kind = "non-standing"
        self.terminals.exit(self.address["b"], 0)
        m = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "start on this")
        self.rt.start(self.team.session("b"), self.team.state)
        self.assertEqual(self.team.launched[0], "b")
        self.assertIn("start on this", self.team.launched[1])
        self.assertEqual(self.store.get(m)["state"], "delivered")
        first = self.team.state["b"]["address"]
        self.assertNotEqual(first, self.address["b"])
        self.terminals.exit(first, 1)
        self.team.state["b"]["starting_at"] -= 1000
        self.rt.tick()
        self.rt.start(self.team.session("b"), self.team.state)
        self.assertNotEqual(self.team.state["b"]["address"], first)
        self.assertEqual(self.team.state["b"]["previous_address"], first)
        self.assertEqual(self.team.state["b"]["startup_mids"], [m])
        self.assertIn("start on this", self.team.launched[1])


    def test_refused_prompt_holds_every_message(self):
        def refuse(*_args, **_kwargs):
            raise TerminalError("blocked")

        self.terminals.send = refuse
        m1 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        m2 = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "y")
        self.rt.tick()
        self.assertEqual({(self.store.get(m)["state"], self.store.get(m)["note"]) for m in (m1, m2)},
                         {("held", "blocked")})

    def test_single_message_reply_names_its_sender(self):
        self.store.add("general", "Kong", "REQUEST", "Coord-a", "a", "look")
        self.rt.tick()
        text = self.prompts[0][1]
        self.assertTrue(text.startswith("[codeteam] #"), text)
        self.assertIn("ANSWER Kong", text)

    def test_stop_types_nothing_into_a_subagent_view(self):
        """/exit typed into a subagent's view would reach that agent, not the session: stop sends no key and
        no /exit, and says it did not stop. With the keyboard left in the agent list on a shown `main`, stop
        sends Esc only to a session recorded idle or done (Esc interrupts a turn), and still types no /exit that call."""
        in_list = SCREEN_MAIN_VIEW.replace("  ⏺ main", "❯ ⏺ main")
        rows = [("subagent view", SCREEN_SUBAGENT_VIEW, "idle", []),
                ("main in the list, working", in_list, "working", []),
                ("main in the list, idle", in_list, "idle", ["\x1b"])]
        record = self.team.state["a"]
        for name, text, status, keys in rows:
            with self.subTest(name):
                self.sent.clear()
                show(self.terminals, self.address["a"], text)
                self.team.state = {"a": {**record, "status": status}}
                self.assertFalse(self.rt.stop(self.team._sessions[0], self.team.state))
                self.assertEqual(self.sent, [(self.address["a"], k) for k in keys])
                self.assertEqual(self.herdr.keys, [])

    def test_hold_notifies_bob_only_with_mail_waiting(self):
        """A view hold tells Bob only when real (not ride-along) mail is waiting, and then once."""
        self.team.draft_alert_min = 0
        a = self.team._sessions[0]
        show(self.terminals, self.address["a"], SCREEN_SUBAGENT_VIEW)
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])
        self.store.add("general", "codeteam", "NOTE", "Coord-a", "a", "patrol lines", ride=True)
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])
        m = self.store.add("general", "Orc", "NOTE", "Coord-a", "a", "held one")
        self.store.mark(m, "held", "agent_blocked")
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(self.herdr.notified, [])
        self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertFalse(self.rt.stop(a, self.team.state))
        self.assertEqual(len(self.herdr.notified), 1)
        self.assertIn("Coord-a", " ".join(self.herdr.notified[0]))

    def test_a_held_view_is_read_again_each_tick(self):
        """A lane recorded as held in a subagent's view has its screen read each tick, mail or not, so the record clears."""
        self.team.state["a"].update(view="request-lead", view_since=loop.clock.now() - 60)
        show(self.terminals, self.address["a"], SCREEN_MAIN_VIEW)
        self.rt.tick()
        self.assertIsNone(self.team.state["a"].get("view"))

    def test_hold_clears_when_the_session_exits(self):
        """A session not running holds nothing: its view record clears on every tick (a state file that already
        says absent too)."""
        t = loop.clock.now()
        self.terminals.exit(self.address["a"], 0)
        self.team.state["a"].update(status="absent", view="request-lead", view_since=t - 60,
                                    view_alerted=True)
        self.rt.tick()
        rec = self.team.state["a"]
        for f in ("view", "view_since", "view_alerted"):
            self.assertFalse(rec.get(f), f)

    def test_held_mail_waits_for_a_change(self):
        """Held mail is not prompted again tick after tick: it goes back to the queue when the session's
        status changes (or it completes a turn)."""
        self.rt.tick()
        m = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.store.mark(m, "held", "agent_blocked")
        self.rt.tick()
        self.rt.tick()
        self.assertEqual(self.prompts, [])
        self.assertEqual(self.store.get(m)["state"], "held")
        self.report("a", "working")
        self.rt.tick()
        self.report("a", "idle")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)
        self.assertEqual(self.store.get(m)["state"], "delivered")

    def episode_notes(self):
        """The NOTEs to the orchestrator that a prompt started no turn."""
        rows = [r for r in self.store.after(0) if r["target"] == "orc" and r["kind"] == "NOTE"]
        return [r["body"] for r in rows if "could not get" in r["body"]]

    def no_turn_notes(self, mid):
        """The no-turn NOTEs that name message mid (one NOTE may name several: "#5 (REQUEST from Orc), #6 (...)")."""
        return [b for b in self.episode_notes() if f"#{mid} (" in b]

    def patch_clock(self):
        """Advance the fake clock one hour, then let the test control each deadline."""
        from unittest import mock
        clock = [loop.clock.now() + 3600]
        patcher = mock.patch.object(loop.clock, "now", lambda: clock[0])
        patcher.start()
        self.addCleanup(patcher.stop)
        return clock

    def stuck_bundle(self, clock, n=3):
        """n messages to a, sent as one prompt that starts no turn on three ticks: the third holds them and starts
        the episode. Later sends start turns. Returns their ids."""
        mids = [self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", f"task {i}") for i in range(n)]
        self.starts_turns = False
        for _ in range(3):
            self.rt.tick()
            clock[0] += TURN_GRACE_S
        self.starts_turns = True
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
        self.report("a", "working")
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
        self.report("a", "working")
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
        self.assertEqual(len(self.prompts), 3)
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
        self.assertEqual(len(self.prompts), 3)
        Runtime(self.team, self.rt.ports, log=lambda *_: None).tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_episode_ends_on_a_status_change(self):
        """A change in the session's status ends the episode: the held mail is released, and prompted once
        the session is ready again."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
        self.report("a", "working")
        self.rt.tick()
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"queued"})
        self.report("a", "idle")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_episode_ends_on_a_completed_turn(self):
        """A turn completing on the session's terminal ends the episode: the held mail is released and prompted."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
        self.report("a", "working")
        self.report("a", "idle")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_episode_ends_when_the_status_seq_moves(self):
        """The last status event's seq moving from its value at the episode's start ends the episode."""
        self.rt.tick()
        self.report("a", "idle")
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
        self.report("a", "idle")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids + [new]}, {"delivered"})

    def test_a_seq_unknown_at_the_start_does_not_end_the_episode(self):
        """The seq comparison runs only when both values are known: an episode that began before any status event
        is not ended by a seq that shows up later."""
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.report("a", "idle")
        self.rt.tick()
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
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
        self.assertEqual(mids, [1, 2, 3])
        new = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "later")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
        attempts = self.store.get(mids[0])["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", WRAPPED_PROMPT)], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual(self.prompt_ids(self.prompts[3][1]), [mids[1], mids[2], new])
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
        self.assertEqual(len(self.prompts), 3)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"held"})
        later = loop.utc_stamp(clock[0] + 5)
        _jsonl(path, [_record("user", later, "<task-notification> lead done"),
                      _record("system", later, subtype="turn_duration")], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"delivered"})
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_a_delivered_compact_is_not_typed_again_within_its_grace(self):
        """deliver marks a /compact runtime command as compacting: it is never put back, so it is typed once, and
        the resume line queued behind it waits out COMPACT_GRACE_S; the resume line is not compacting."""
        clock = self.patch_clock()
        self.answer_started_without_status()
        c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a",
                           "/compact Keep the Refocus report and the handoff above verbatim as the working state.")
        resume = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "Compaction done. Carry on.")
        self.rt.tick()
        self.assertEqual([t for _, t in self.prompts], [self.store.get(c)["body"]])
        self.assertTrue(self.team.state["a"]["compacting"])
        clock[0] += TURN_GRACE_S
        self.rt.tick()
        self.assertEqual(len(self.prompts), 1)
        self.assertEqual(self.store.get(c)["state"], "delivered")
        self.assertEqual(self.store.get(resume)["state"], "queued")
        clock[0] += COMPACT_GRACE_S
        self.rt.tick()
        self.assertEqual([t for _, t in self.prompts], [self.store.get(m)["body"] for m in (c, resume)])
        self.assertEqual({self.store.get(m)["state"] for m in (c, resume)}, {"delivered"})
        self.assertFalse(self.team.state["a"]["compacting"])

    def test_a_slash_command_typed_into_an_idle_or_error_session_ran_when_its_transcript_says_so(self):
        """A runtime slash command such as /mcp reconnect starts no turn: the session stays idle and its
        status seq still, and Claude Code writes the command and its output to the transcript at once. A
        typed record after the delivery is the command running: the message stays delivered, is not typed again,
        opens no no-turn episode and the session's next mail is prompted (Orc-Moot #4385, Orc-Codeteam-jj #4384:
        the /mcp reconnect broadcast of 2026-11-14 held the mail of 58 sessions in five teams at 21:4x; DECISIONS 493)."""
        for status in ("idle", "error"):
            with self.subTest(status=status):
                if status == "error":
                    self.doCleanups()
                    self.setUp()
                self.report("a", status)
                path = self.episode_transcript()
                clock = self.patch_clock()
                self.answer_started_without_status()
                cmd = "/mcp reconnect plugin:mootx01:memory"
                c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", cmd)
                self.rt.tick()
                self.assertEqual([t for _, t in self.prompts], [cmd])
                self.assertIs(self.team.state["a"]["awaiting_turn"], True)
                ran = loop.utc_stamp(clock[0] + 1)
                _jsonl(path, [_record("user", ran, "<local-command-caveat>The command below was run directly in Claude "
                                      "Code</local-command-caveat>", isMeta=True),
                              _record("user", ran, "<command-name>/mcp</command-name>\n<command-message>mcp</command-message>"
                                      "\n<command-args>reconnect plugin:mootx01:memory</command-args>"),
                              _record("user", ran, "<local-command-stdout>Successfully reconnected to plugin:mootx01:memory"
                                      "</local-command-stdout>")], mode="a")
                for _ in range(3):
                    clock[0] += TURN_GRACE_S
                    self.rt.tick()
                self.assertEqual(len(self.prompts), 1)
                self.assertEqual(self.store.get(c)["state"], "delivered")
                self.assertFalse(self.team.state["a"].get("awaiting_turn"))
                self.assertFalse(self.team.state["a"].get("no_turn"))
                self.assertEqual(self.episode_notes(), [])
                mail = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
                self.rt.tick()
                self.assertEqual(self.store.get(mail)["state"], "delivered")

    def test_a_slash_command_with_nothing_in_the_idle_transcript_stays_delivered(self):
        """The same command with no typed record after its delivery (only the earlier prompt's) was delivered when
        its send returned: it is never put back or typed again, and the next mail goes after the grace."""
        self.episode_transcript()
        clock = self.patch_clock()
        self.answer_started_without_status()
        c = self.store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/mcp reconnect plugin:mootx01:memory")
        self.rt.tick()
        for _ in range(3):
            clock[0] += TURN_GRACE_S
            self.rt.tick()
        self.assertEqual(len(self.prompts), 1)
        self.assertEqual(self.store.get(c)["state"], "delivered")
        self.assertFalse(self.team.state["a"].get("no_turn"))
        mail = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "x")
        self.rt.tick()
        self.assertEqual(self.store.get(mail)["state"], "delivered")

    def episode_transcript(self):
        """A transcript for session a whose last [codeteam] prompt ran before the episode; its path."""
        path = loop.root / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", "[codeteam] #1 an earlier prompt"),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        self.team.state["a"].update(sid="s-a", transcript=str(path))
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
        ran = self.prompts[-1][1]
        extra = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "not in that prompt")
        self.store.mark(extra, "held", "agent_blocked")
        attempts = {m: self.store.get(m)["attempts"] for m in mids}
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        n = len(self.prompts)
        self.rt.tick()
        clock[0] += TURN_GRACE_S
        self.rt.tick()
        self.assertEqual({m: self.store.get(m)["state"] for m in mids}, {m: "delivered" for m in mids})
        self.assertEqual({m: self.store.get(m)["attempts"] for m in mids}, attempts)
        later = [i for _, text in self.prompts[n:] for i in self.prompt_ids(text)]
        self.assertFalse(set(mids) & set(later), later)
        self.assertIn(extra, later)
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_an_id_quoted_in_a_body_is_not_settled(self):
        """Only a header at a line start or right after "[codeteam] " names a message: held X's body quoting
        held Y's header mid-line leaves Y to be released and prompted, while X is settled."""
        path = self.episode_transcript()
        s = self.team._sessions[0]
        self.rt.tick()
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
        n = len(self.prompts)
        self.rt.tick()
        self.assertEqual(self.store.get(x)["state"], "delivered")
        self.assertEqual(self.store.get(x)["attempts"], attempts)
        self.assertEqual([i for _, text in self.prompts[n:] for i in self.prompt_ids(text)], [y])
        self.assertEqual(self.store.get(y)["state"], "delivered")

    def test_a_header_with_another_kind_or_sender_is_not_settled(self):
        """A header names a held row only when id, kind, sender and recipient all match it: in the prompt that
        ran, #1's header matches and #1 is settled; #2's names another kind and #3's another sender, so those
        two are released and prompted."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        m1, m2, m3 = self.stuck_bundle(clock)
        ran = (self.prompts[-1][1]
               .replace(f"#{m2} REQUEST from Orc to Coord-a:", f"#{m2} NOTE from Orc to Coord-a:")
               .replace(f"#{m3} REQUEST from Orc to Coord-a:", f"#{m3} REQUEST from Kong to Coord-a:"))
        self.assertEqual(self.prompt_ids(ran), [m1, m2, m3])
        attempts = self.store.get(m1)["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        n = len(self.prompts)
        self.rt.tick()
        self.assertEqual(self.store.get(m1)["attempts"], attempts)
        self.assertEqual([i for _, text in self.prompts[n:] for i in self.prompt_ids(text)], [m2, m3])
        self.assertEqual({self.store.get(m)["state"] for m in (m1, m2, m3)}, {"delivered"})

    def test_a_single_message_prompt_that_ran_settles_it(self):
        """The one-message prompt shape, "[codeteam] #N KIND from S to R:", names its message: it is settled
        and nothing is prompted."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        (m,) = self.stuck_bundle(clock, n=1)
        ran = self.prompts[-1][1]
        self.assertTrue(ran.startswith(f"[codeteam] #{m} REQUEST from Orc to Coord-a:\n"), ran)
        attempts = self.store.get(m)["attempts"]
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", ran)], mode="a")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 3)
        self.assertEqual(self.store.get(m)["state"], "delivered")
        self.assertEqual(self.store.get(m)["attempts"], attempts)
        self.assertFalse(self.team.state["a"].get("no_turn"))

    def test_a_status_change_releases_all_held_mail_whatever_the_transcript(self):
        """A status change is checked before the transcript: it ends the episode and releases every held
        message, those the transcript's later prompt names too, and all are prompted once the session is ready."""
        path = self.episode_transcript()
        clock = self.patch_clock()
        mids = self.stuck_bundle(clock)
        _jsonl(path, [_record("user", "2026-11-01T10:30:00Z", self.prompts[-1][1])], mode="a")
        self.report("a", "working")
        self.rt.tick()
        self.assertEqual({self.store.get(m)["state"] for m in mids}, {"queued"})
        self.report("a", "idle")
        self.rt.tick()
        self.assertEqual(len(self.prompts), 4)
        self.assertEqual(self.prompt_ids(self.prompts[3][1]), mids)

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
        self.terminals.exit(self.address["b"], 0)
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
        self.terminals.exit(self.address["b"], 0)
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


@pytest.mark.parametrize("main, ended, draft, pills, keys, delivered, raised", [
    ("idle", False, False, 0, ["down", "up", "enter", "esc"], True, False),
    ("working", True, False, 0, ["down", "up", "enter", "esc"], True, False),
    ("working", False, False, 0, [], False, False),
    ("idle", False, True, 0, ["down", "up", "enter", "esc"], True, False),
    ("idle", False, False, 99, ["down"] * 8, False, True),
    ("idle", False, False, 1, ["down", "down", "enter", "esc"], True, False),
], ids=["idle-main-gets-its-mail", "main-between-turns-gets-its-mail", "busy-main-holds-it",
        "drafted-view-gets-its-mail", "walk-cap-raises-once", "one-pill-delivers"])
def test_mail_reaches_main_behind_an_agent_view(tmp_path, main, ended, draft, pills, keys, delivered, raised):
    """Walk an idle or between-turns main out of a subagent view before delivering its mail.

    A busy main holds it; unsent text in the view's input box does not stop the walk. Footer pills add steps, and a
    walk that cannot reach main stops at eight keys and raises one NOTE to the orchestrator, even on later ticks.
    """
    team = FakeTeam(tmp_path, ["a"])
    if ended:
        path = tmp_path / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", "look at this"),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        team.state["a"] = {"sid": "s-a", "transcript": str(path)}
    herdr = FakeHerdr({"a": main})
    pane = AgentListPane(pills=pills)
    if draft:
        pane.base = SCREEN_DRAFTED_SUBAGENT_VIEW
    pressed, prompts = [], []

    def on_input(address, text):
        if text in KEYS:
            pressed.append(KEYS[text])
            show(terminals, address, pane.press(KEYS[text]))
        else:
            prompts.append((address, text))
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    store = loop.FakeMailStore(loop.clock)
    rt = make_runtime(team, log=lambda *_: None, herdr=herdr, store=store, terminals=terminals)
    seat = put_seat(rt, team.sessions()[0], "a")
    terminals.report(seat, main)
    show(terminals, seat, pane.screen())
    m = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "for the session, not its lead")
    for _ in range(12):
        in_view = pane.base in (SCREEN_SUBAGENT_VIEW, SCREEN_DRAFTED_SUBAGENT_VIEW)
        rt.tick()
        if in_view:
            assert prompts == []
    notices = [(r["channel"], r["sender"], r["kind"], r["recipient"], r["target"])
               for r in store.recent() if r["target"] == "orc"]
    assert (pressed, notices) == (
        keys, [("general", "codeteam", "NOTE", team.t.orc_name(), "orc")] if raised else [])
    assert herdr.keys == herdr.prompts == []
    if delivered:
        assert [(address, "for the session, not its lead" in text) for address, text in prompts] == [(seat, True)]
        assert store.get(m)["state"] == "delivered"
    else:
        assert prompts == []
        assert (store.get(m)["state"], store.get(m)["attempts"]) == ("queued", 0)


@pytest.mark.parametrize("call, screen, options, hold, logged", [
    pytest.param("read", SCREEN_PERMISSION, {}, None, False, id="read"),
    pytest.param("keys", SCREEN_MAIN_VIEW.replace("  ⏺ main", "❯ ⏺ main"), {"esc_ok": True}, "task list", True,
                 id="esc-out-of-task-list"),
    pytest.param("keys", SCREEN_SUBAGENT_VIEW, {"leave_view": True}, "agent view", True, id="walk-key-not-counted"),
])
def test_screen_hold_when_the_terminal_refuses(exit_dialog_setup, call, screen, options, hold, logged):
    setup = exit_dialog_setup
    terminals = setup.rt.terminals
    terminals.write(put_seat(setup.rt, setup.session, "extract"), screen)

    def refuse(*_args, **_kwargs):
        raise TerminalError("finished", "gone")

    setattr(terminals, call, refuse)
    st = setup.team.load_state()
    assert setup.rt.screen_hold(setup.session, st, **options) == hold
    assert not st["extract"].get("walk_keys")
    assert any("finished: gone" in line for line in setup.logs) is logged


_CANCELLED = "exit cancelled, left for a person"
_DROPPED = {"stopping_at": None}
_PENDING = {"stop_reason": "asked", "stopping_at": NOW}


@pytest.mark.parametrize("selected, mode, fails, stopped, keys, fields, log", [
    pytest.param(1, "close", None, True, [("extract", "1")], _PENDING, None, id="dialog-exit-and-stop"),
    pytest.param(2, "unchanged", None, False, [("extract", "1"), ("extract", "esc")], _DROPPED, _CANCELLED,
                 id="exit-not-selected-dropped"),
    pytest.param(1, "unchanged", "read", False, [("extract", "1")], _DROPPED, _CANCELLED,
                 id="read-after-exit-fails-dropped"),
    pytest.param(1, "unchanged", "enter", False, [("extract", "1")], _DROPPED, _CANCELLED,
                 id="enter-after-exit-fails-dropped"),
])
def test_real_stop_forced(exit_dialog_setup, monkeypatch, selected, mode, fails, stopped, keys, fields, log):
    setup = exit_dialog_setup
    setup.team._write_state({"extract": {"state_since": NOW - 120}})
    address = put_seat(setup.rt, setup.session, "extract")
    setup.rt.terminals.report(address, "idle")
    st = setup.team.load_state()
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, st, "extract")
    sent = []
    terminals = setup.rt.terminals
    pane = ExitDialogPane(selected, mode)
    show(terminals, address, pane.screen())
    read, terminal_keys = terminals.read, terminals.keys

    def on_input(target, text):
        sent.append((target, text))
        show(terminals, target, pane.press(text))

    def read_screen(target, lines=0, machine=None):
        if fails == "read" and sent:
            raise TerminalError("finished", "gone")
        return read(target, lines, machine)

    def send_keys(target, pressed, machine=None):
        if fails == "enter" and sent:
            raise TerminalError("finished", "gone")
        return terminal_keys(target, pressed, machine)

    terminals.set_input(on_input)
    terminals.read, terminals.keys = read_screen, send_keys
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    assert setup.rt.stop(setup.session, st) is stopped
    assert sent == [(address, {"enter": "\r", "esc": "\x1b"}.get(key, key)) for _, key in keys]
    assert setup.herdr.keys == []
    assert "bg_until" not in st["extract"]
    assert {k: st["extract"].get(k) for k in fields} == fields
    if log:
        assert any(log in line for line in setup.logs)


@pytest.mark.parametrize("selected, mode, reason, reads, holds, keys, bg", [
    pytest.param(2, "close", "sleep", 1, ["exit dialog"], ["3"], True, id="move-to-background-selected"),
    pytest.param(None, None, "sleep", 1, [None], [], False, id="phrases-in-conversation"),
    pytest.param(1, "unchanged", "asked", 2, ["exit dialog", "exit dialog"], ["1", "enter"], False,
                 id="asked-answered-once"),
])
def test_real_screen_hold_exit_dialog(exit_dialog_setup, monkeypatch, selected, mode, reason, reads, holds, keys, bg):
    setup = exit_dialog_setup
    rec = {"stop_reason": reason, "stopping_at": NOW - 1, "exit_confirmed": False, "state_since": NOW - 120}
    setup.team._write_state({"extract": rec})
    address = put_seat(setup.rt, setup.session, "extract")
    st = setup.team.load_state()
    terminals = setup.rt.terminals
    sent, observed = [], []
    read = terminals.read

    def read_screen(target, lines=0, machine=None):
        observed.append((target, len(sent)))
        return read(target, lines, machine)

    terminals.read = read_screen
    if selected:
        pane = ExitDialogPane(selected, mode)
        show(terminals, address, pane.screen())

        def on_input(target, text):
            sent.append((target, text))
            show(terminals, target, pane.press(text))

        terminals.set_input(on_input)
    else:
        show(terminals, address, "A previous dialog looked like this:\n```\nBackground work is running\n"
             "❯ 1. Exit and stop tasks\nEnter to confirm · Esc to cancel\n```\n"
             "That was a quote, not a live dialog.\n────────────────────────────────\n"
             "❯\n────────────────────────────────\n")
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    assert [setup.rt.screen_hold(setup.session, st) for _ in range(reads)] == holds
    if selected:
        assert sum(target == address and count == 0 for target, count in observed) == 1
    assert sent == [(address, {"enter": "\r", "esc": "\x1b"}.get(key, key)) for key in keys]
    assert setup.herdr.keys == []
    rec = st["extract"]
    if bg:
        assert rec["bg_until"] == NOW + 600
        assert setup.logs == ["exit Coord-extract cancelled: background work is running; left alone for 10 min"]
    else:
        assert "bg_until" not in rec
        assert not any("cancelled" in line for line in setup.logs)


@pytest.mark.parametrize("mode, reason, late, keys, fields", [
    pytest.param("close", "asked", False, ["1"], {"stopping_at": NOW - 1}, id="asked-close"),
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
    setup.team._write_state(state)
    address = put_seat(setup.rt, setup.session, "extract")
    st = setup.team.load_state()
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    pane = ExitDialogPane(1, mode)
    terminals = setup.rt.terminals
    sent = []

    def on_input(target, text):
        sent.append((target, text))
        show(terminals, target, pane.press(text))

    terminals.set_input(on_input)
    show(terminals, address, "❯ " if late else pane.screen())
    setup.rt.confirm_exit(setup.session, st)
    if late:
        assert sent == []
        show(terminals, address, pane.screen())
        assert setup.rt.screen_hold(setup.session, st) == "exit dialog"
    assert sent == [(address, {"enter": "\r", "esc": "\x1b"}.get(key, key)) for key in keys]
    assert setup.herdr.keys == []
    assert {k: st["extract"].get(k) for k in fields} == fields


@pytest.mark.parametrize("reason, stopping_at, dialog, down, keys, reads, hold, ticks", [
    pytest.param("asked", 999910.0, True, False, ["1", "\r"], True, False, 1, id="asked-at-grace"),
    pytest.param("sleep", 999910.0, True, False, ["3"], True, True, 1, id="sleep-at-grace"),
    pytest.param("asked", 999911.0, True, False, [], False, False, 1, id="before-grace"),
    pytest.param("asked", 999910.0, False, False, [], True, False, 1, id="no-dialog"),
    pytest.param("asked", 999910.0, False, False, [], True, False, 2, id="no-dialog-second-tick"),
    pytest.param("asked", 999910.0, True, True, ["1", "\r"], True, False, 1, id="down-marker"),
])
def test_tick_late_exit_dialog(exit_dialog_setup, monkeypatch, reason, stopping_at, dialog, down, keys, reads, hold, ticks):
    setup = exit_dialog_setup
    setup.team._write_state({"extract": {"stop_reason": reason, "stopping_at": stopping_at,
                                         "exit_confirmed": False, "status": "working",
                                         "state_since": 999800.0}})
    address = put_seat(setup.rt, setup.session, "extract")
    terminals = setup.rt.terminals
    terminals.report(address, "working")
    pane = ExitDialogPane(1, "close" if hold else "unchanged")
    show(terminals, address, pane.screen() if dialog else "❯ ")
    sent, observed = [], []
    read = terminals.read

    def on_input(target, text):
        sent.append((target, text))
        show(terminals, target, pane.press(text))

    def read_screen(target, lines=0, machine=None):
        observed.append((target, lines, len(sent)))
        return read(target, lines, machine)

    terminals.set_input(on_input)
    terminals.read = read_screen
    if down:
        loop.files.write_text(setup.team.dir / "down", "down\n")
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    setup.rt.tick()
    assert sent == [(address, key) for key in keys]
    assert bool(observed) is reads
    assert all(target == address for target, _, _ in observed)
    if dialog and reads:
        assert sum(count == 0 for _, _, count in observed) == 1
    assert setup.herdr.keys == []
    if ticks == 2:
        first_reads = len(observed)
        setup.rt.tick()
        assert len(observed) == first_reads
    rec = setup.team.load_state()["extract"]
    if hold:
        assert rec["bg_until"] == 1_000_600.0
        assert rec["stopping_at"] is None
    if not dialog or not reads:
        assert rec["stopping_at"] == stopping_at
        assert rec["exit_confirmed"] is False
