"""codeteam v2 unit tests: background work, cancelled exits and starved lanes."""
import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from conftest import NOW, P, S  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402


@pytest.mark.parametrize("reason, task, completed, prior, hold, expected", [
    ("sleep", True, False, False, False, False),
    ("idle", True, False, False, False, False),
    ("swap", True, False, False, False, False),
    pytest.param("agents", True, False, False, False, False, id="agents-running-task"),
    pytest.param("agents", False, False, False, True, False, id="agents-active-hold"),
    pytest.param("agents", False, False, False, False, True, id="agents-no-task-or-hold"),
    ("asked", True, False, False, False, True),
    ("sleep", True, True, False, False, True),
    pytest.param("sleep", True, "queue", False, False, True, id="queue-completion"),
    ("sleep", True, False, True, False, True),
    ("sleep", False, False, False, True, False),
])
def test_stop_background_work(tmp_path, reason, task, completed, prior, hold, expected):
    transcript = tmp_path / "session.jsonl"
    records = []
    if task:
        records.append({"type": "assistant", "timestamp": datetime.fromtimestamp(
            NOW - (200 if prior else 50), timezone.utc).isoformat(), "message": {"content": [
                {"type": "tool_use", "name": "Bash", "id": "toolu_01RW", "input": {
                    "command": "run tests", "description": "Run training's zone integration tests again after the doc join",
                    "run_in_background": True}}]}})
    if completed:
        notification = ("<task-notification><tool-use-id>toolu_01RW</tool-use-id>"
                        "<status>completed</status></task-notification>")
        record = {"timestamp": datetime.fromtimestamp(NOW - 10, timezone.utc).isoformat()}
        if completed == "queue":
            record.update(type="queue-operation", content=notification)
        else:
            record.update(type="user", message={"content": notification})
        records.append(record)
    transcript.write_text("".join(json.dumps(record) + "\n" for record in records))
    prompts = []
    ident = {"pid": 4100, "birth": "1000"}         # the process this start recorded, still in its pane
    rt = SimpleNamespace(herdr=SimpleNamespace(agent_prompt=lambda agent, text: prompts.append(text),
                                               agent_identity=lambda agent: dict(ident)),
                         log=lambda message: None, screen_hold=lambda *args, **kwargs: False,
                         transcript=lambda rec: transcript)
    session = SimpleNamespace(key="a", agent="agent-a", display="Coord-a")
    rec = {"status": "idle", "starting_at": NOW - 100, "identity": dict(ident)}
    if hold:
        rec["bg_until"] = NOW + 60
    with patch("codeteam2.scheduler.ts", return_value=NOW):
        result = Runtime.stop(rt, session, {"a": rec}, reason)
    assert result is expected
    assert prompts == (["/exit"] if expected else [])
    if task and not completed and not prior and reason != "asked":
        assert rec["bg_until"] == NOW + 600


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
        notes, logs = [], []
        names = {"a": "Coord-a", "b": "Coord-b"}
        team = SimpleNamespace(cap=4, session=lambda k: SimpleNamespace(display=names[k]),
                               t=SimpleNamespace(orc_name=lambda: "Orc-Test"))
        rt = SimpleNamespace(team=team, log=logs.append,
                             store=SimpleNamespace(add=lambda *a: notes.append(a)))
        st = {}
        Runtime.starve(rt, SimpleNamespace(key="c", display="Coord-c"), 61, ("a", "b"), st)
        self.assertTrue(st["c"]["starve_alerted"])
        self.assertEqual(len(notes), 1)
        channel, sender, kind, to, key, text = notes[0]
        self.assertEqual((channel, sender, kind, to, key), ("general", "codeteam", "NOTE", "Orc-Test", "orc"))
        self.assertIn("Coord-c has waited 61 min for one of the 4 lane slots", text)
        self.assertIn("each /exit of Coord-a, Coord-b was cancelled or withheld for background work", text)
