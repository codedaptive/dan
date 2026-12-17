# codechi:test rit
"""codeteam v2 unit tests: background work, cancelled exits and starved lanes."""
import unittest
from types import SimpleNamespace

import pytest
from dan.scheduler.background_tasks import _apply  # noqa: E402
from dan.testing.scheduler import FakeStore

from loop_support import (
    BG_BLOB_CALL,
    BG_BLOB_ERROR,
    BG_CALL,
    BG_ERROR,
    BG_STARTED,
    NOW,
    make_runtime,
    P,
    S,
)


@pytest.mark.parametrize("lines, expected", [
    pytest.param((BG_CALL, BG_ERROR, BG_BLOB_CALL, BG_BLOB_ERROR), {}, id="error-sequence"),
    pytest.param((BG_BLOB_CALL,), {}, id="blob-call-does-not-start"),
    pytest.param((BG_CALL, BG_STARTED),
                 {"toolu_01XYN4DX2qMzXJ3yUvuGH1zj": "Preflight flagged-lane filter"}, id="ordinary-result"),
])
def test_apply_background_records(lines, expected):
    running = {}
    for raw in lines:
        _apply(raw, None, running)
    assert running == expected


class BackgroundWorkTests(unittest.TestCase):
    def test_background_work_is_not_ended_for_idleness(self):
        st = {"a": {"state_since": NOW - 7 * 3600, "bg_until": NOW + 600}}
        self.assertFalse([x for x in P(status={"a": "idle"}, st=st, idle_exit_min=360) if x[0] == "stop"])
        st["a"]["bg_until"] = NOW - 1                       # once the hold ends: idle exit may try again
        self.assertIn(("stop", "a", "idle"), P(status={"a": "idle"}, st=st, idle_exit_min=360))

    def test_a_cancelled_exit_holds_the_lane_for_bg_hold_s(self):
        # D436 (Orc-Tessera #4220): a swapped lane whose own land runs in the background is asked again after
        # BG_HOLD_S (10 min), not an hour, so it yields its slot soon after the land ends.
        st = {"a": {"bg_until": NOW + 600}}
        held = P(status={"a": "idle", "b": "absent"}, st={"a": {**st["a"], "state_since": NOW - 3600}},
                 pending={"b": [(1, NOW - 60)]}, cap=1)
        self.assertNotIn(("stop", "a", "swap"), held)      # within the hold: not swapped again
        later = P(status={"a": "idle", "b": "absent"}, st={"a": {**st["a"], "state_since": NOW - 3600}},
                  pending={"b": [(1, NOW - 60)]}, cap=1, now=NOW + 601)
        self.assertIn(("stop", "a", "swap"), later)        # after it: swapped for the lane with mail

    def test_a_lane_starved_behind_a_cancelled_exit_is_named_once(self):
        # D550 (Orc-Tessera #4616): Coord-sync waited 17 h at the cap while Coord-tools' /exit was cancelled, round
        # after round, for a stuck background command.
        sessions = S + [("c", "lane")]
        st = {"a": {"state_since": NOW - 3600, "bg_until": NOW + 300}, "b": {"state_since": NOW - 60}}
        args = dict(sessions=sessions, status={"a": "idle", "b": "working", "c": "absent"},
                    pending={"c": [(3, NOW - 61 * 60)]}, cap=2)
        acts = P(st=st, **args)
        self.assertIn(("starve", "c", 61, ("a",)), acts)
        self.assertNotIn(("start", "c"), acts)
        self.assertFalse([x for x in P(st={**st, "c": {"starve_alerted": True}}, **args) if x[0] == "starve"])
        # a swap is made this tick (b idle long enough): the slot is coming, so nothing is said
        st["b"] = {"state_since": NOW - 25 * 60}
        acts = P(st=st, **{**args, "status": {"a": "idle", "b": "idle", "c": "absent"}})
        self.assertIn(("stop", "b", "swap"), acts)
        self.assertFalse([x for x in acts if x[0] == "starve"])

    def test_the_starve_note_goes_to_the_orchestrator_and_marks_the_wait(self):
        logs = []
        names = {"a": "Coord-a", "b": "Coord-b"}
        team = SimpleNamespace(cap=4, session=lambda k: SimpleNamespace(display=names[k]),
                               data=SimpleNamespace(manifest={"seats": {"orchestrator": "Orc-Test"}}))
        rt = make_runtime(team, log=logs.append, store=FakeStore())
        st = {}
        rt.starve(SimpleNamespace(key="c", display="Coord-c"), 61, ("a", "b"), st)
        notes = rt.store.pending()
        self.assertTrue(st["c"]["starve_alerted"])
        self.assertEqual(len(notes), 1)
        channel, sender, kind, to, key, text = (notes[0][k] for k in ("channel", "sender", "kind", "recipient", "target", "body"))
        self.assertEqual((channel, sender, kind, to, key), ("general", "codeteam", "NOTE", "Orc-Test", "orc"))
        self.assertIn("Coord-c has waited 61 min for one of the 4 lane slots", text)
        self.assertIn("each /exit of Coord-a, Coord-b was cancelled or withheld for background work", text)
