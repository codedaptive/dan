# codechi:test rit
"""codeteam v2 unit tests: a session between turns (transcript_state)."""
import datetime as dt
import json
import unittest
from pathlib import Path

import pytest

from dan.testing import scheduler as loop

from loop_support import (  # noqa: E402
    NOW,
    WRAPPED_PROMPT,
    FakeHerdr,
    FakeTeam,
    P,
    _jsonl,
    _record,
    delivered,
    make_runtime,
)


class BetweenTurnsTests(unittest.TestCase):
    """A session herdr shows working because of a background agent it started, its own turn over, takes its
    mail (2026-10-29: coordinators with background leads were deaf for the leads' whole run)."""

    def test_plan_delivers_between_turns_and_nothing_else(self):
        pend = {"a": [(1, NOW - 5)]}
        acts = P(status={"a": "working"}, pending=pend, between_turns={"a"})
        self.assertEqual(delivered(acts, "a"), [(1,)])
        self.assertFalse(delivered(P(status={"a": "working"}, pending=pend), "a"))
        # never stopped for idleness or a swap: its background work is running
        acts = P(status={"a": "working"}, pending={}, between_turns={"a"}, idle_exit_min=1,
                 st={"a": {"state_since": NOW - 7200}})
        self.assertFalse([x for x in acts if x[0] == "stop"])

    def test_transcript_state(self):
        from dan.scheduler.transcript_state import transcript_state
        rows = [{"type": "user", "timestamp": "2026-10-29T22:00:00Z", "message": {"content": "[codeteam] #1 hi"}},
                {"type": "assistant", "timestamp": "2026-10-29T22:00:02Z", "message": {"content": [{"type": "text", "text": "ok"}]}},
                {"type": "system", "subtype": "turn_duration", "timestamp": "2026-10-29T22:00:03Z"}]
        path = Path("/session.jsonl")
        loop.write(path, "\n".join(json.dumps(r) for r in rows) + "\n")
        state, prompt = transcript_state(loop.files, path)
        self.assertEqual(state, "ended")
        self.assertAlmostEqual(prompt, dt.datetime(2026, 10, 29, 22, 0, tzinfo=dt.timezone.utc).timestamp())
        # a task notification starts a turn: in turn, and not our prompt
        loop.files.append(path, json.dumps({"type": "user", "timestamp": "2026-10-29T22:05:00Z",
                                "message": {"content": "<task-notification>done</task-notification>"}}) + "\n")
        state, prompt2 = transcript_state(loop.files, path)
        self.assertEqual((state, prompt2), ("in-turn", prompt))
        # then someone runs /mcp by hand: no turn
        loop.files.append(path, json.dumps({"type": "user", "timestamp": "2026-10-29T22:06:00Z",
                                "message": {"content": "<local-command-stdout>Reconnected</local-command-stdout>"}}) + "\n")
        self.assertEqual(transcript_state(loop.files, path)[0], "ended")

    def test_transcript_state_counts_a_pasted_codeteam_prompt(self):
        """A [codeteam] prompt Claude Code records wrapped in <pasted_content ...> is codeteam's prompt: its
        timestamp is the prompt epoch, whether the content is a string or a list of text blocks."""
        from dan.scheduler.transcript_state import transcript_state
        t0 = dt.datetime(2026, 11, 1, 10, 0, 0, tzinfo=dt.timezone.utc).timestamp()
        t1 = dt.datetime(2026, 11, 1, 10, 10, 0, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", WRAPPED_PROMPT),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        self.assertEqual(transcript_state(loop.files, str(path)), ("ended", t0))
        _jsonl(path, [_record("user", "2026-11-01T10:10:00Z", [{"type": "text", "text": WRAPPED_PROMPT}]),
                      _record("assistant", "2026-11-01T10:10:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:10:03Z", subtype="turn_duration")], mode="a")
        self.assertEqual(transcript_state(loop.files, str(path)), ("ended", t1))

    def test_task_notification_and_other_pasted_content_do_not_move_the_prompt(self):
        """After a wrapped [codeteam] prompt, a task notification and a pasted_content that is not a [codeteam]
        prompt are turns of their own but not codeteam's prompt: the prompt epoch stays at the wrapped one."""
        from dan.scheduler.transcript_state import transcript_state
        t0 = dt.datetime(2026, 11, 1, 10, 0, 0, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", WRAPPED_PROMPT),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        self.assertEqual(transcript_state(loop.files, str(path)), ("ended", t0))
        _jsonl(path, [_record("user", "2026-11-01T10:05:00Z", "<task-notification>done</task-notification>")],
               mode="a")
        self.assertEqual(transcript_state(loop.files, str(path)), ("in-turn", t0))
        pasted = '<pasted_content id="c3">\nthe build log: [codeteam] is only in here\n</pasted_content>'
        _jsonl(path, [_record("user", "2026-11-01T10:06:00Z", pasted)], mode="a")
        self.assertEqual(transcript_state(loop.files, str(path)), ("in-turn", t0))

    def test_idle_compaction_after_the_turn_keeps_it_between_turns(self):
        """An idle compaction summary leaves the preceding ended state visible to between_turns (the tail of
        aimodel's Coord-training on 2026-11-08, whose mail was held 11 h while its background lead ran)."""
        from dan.scheduler.transcript_state import transcript_state
        t0 = dt.datetime(2026, 11, 8, 10, 0, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s-a.jsonl"
        _jsonl(path, [
            _record("user", "2026-11-08T10:00:00Z", WRAPPED_PROMPT),
            _record("assistant", "2026-11-08T10:00:02Z", [{"type": "text", "text": "Done"}]),
            _record("system", "2026-11-08T10:00:03Z", subtype="stop_hook_summary"),
            _record("system", "2026-11-08T10:00:04Z", subtype="turn_duration", pendingBackgroundAgentCount=1),
            *[{"type": kind} for kind in ("last-prompt", "custom-title", "agent-name", "agent-setting",
                                          "mode", "permission-mode", "atis-latch")],
            _record("system", "2026-11-08T10:05:00Z", subtype="compact_boundary",
                    content="Conversation compacted", compactMetadata={"trigger": "auto"}),
            {"type": "user", "timestamp": "2026-11-08T10:05:01Z", "isCompactSummary": True,
             "isVisibleInTranscriptOnly": True, "message": {"role": "user", "content":
             "This session is being continued from a previous conversation that ran out of context."}},
            *[{"type": "attachment", "attachment": {"type": kind}}
              for kind in ("directory", "file", "reminder")],
            _record("system", "2026-11-08T10:05:02Z", subtype="informational",
                    content="Compacted while idle, before the prompt cache expired"),
            {"type": "last-prompt"}, {"type": "permission-mode"},
            {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-11-08T10:06:00Z"},
            {"type": "queue-operation", "operation": "remove", "timestamp": "2026-11-08T10:06:01Z"},
            {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-11-08T10:07:00Z"},
            {"type": "queue-operation", "operation": "remove", "timestamp": "2026-11-08T10:07:01Z"},
        ])
        self.assertEqual(transcript_state(loop.files, str(path)), ("ended", t0))
        store = loop.FakeStore()
        rt = make_runtime(FakeTeam(d, ["a"]), log=lambda *_: None, herdr=FakeHerdr({"a": "working"}), store=store)
        rec = {"sid": "s-a", "transcript": str(path), "awaiting_turn": False, "delivered_at": t0}
        self.assertTrue(rt.between_turns("a", rec, NOW))


    def test_compaction_inside_a_turn_stays_in_turn(self):
        """A compaction summary after a tool result leaves the transcript in-turn."""
        from dan.scheduler.transcript_state import transcript_state
        t0 = dt.datetime(2026, 11, 8, 10, 0, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s-a.jsonl"
        _jsonl(path, [
            _record("user", "2026-11-08T10:00:00Z", WRAPPED_PROMPT),
            _record("assistant", "2026-11-08T10:00:01Z",
                    [{"type": "tool_use", "id": "tool-1", "name": "Read", "input": {}}]),
            _record("user", "2026-11-08T10:00:02Z",
                    [{"type": "tool_result", "tool_use_id": "tool-1", "content": "result"}]),
            _record("system", "2026-11-08T10:00:03Z", subtype="compact_boundary",
                    content="Conversation compacted", compactMetadata={"trigger": "auto"}),
            {"type": "user", "timestamp": "2026-11-08T10:00:04Z", "isCompactSummary": True,
             "isVisibleInTranscriptOnly": True, "message": {"role": "user", "content": "Summary"}},
        ])
        self.assertEqual(transcript_state(loop.files, str(path)), ("in-turn", t0))

    def test_between_turns_clears_awaiting_for_a_queued_prompt(self):
        """A prompt typed during a turn joins Claude Code's queue: an enqueue record after the delivery clears
        awaiting_turn, so the prompt is not typed again when the turn ends (2026-11-06, #10011 three times). An
        enqueue from before the delivery does not."""
        t0 = dt.datetime(2026, 11, 6, 8, 25, 21, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-06T08:00:00Z", "[codeteam] #1 NOTE from Orc to a:\nold"),
                      _record("system", "2026-11-06T08:03:02Z", subtype="turn_duration"),
                      {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-11-06T08:10:00Z"}])
        store = loop.FakeStore()
        rt = make_runtime(FakeTeam(d, ["a"]), log=lambda *_: None, herdr=FakeHerdr({"a": "working"}), store=store)
        rec = {"sid": "s-a", "transcript": str(path), "awaiting_turn": True, "delivered_at": t0}
        rt.between_turns("a", rec, NOW)
        self.assertTrue(rec["awaiting_turn"])          # the old enqueue is not this prompt
        _jsonl(path, [{"type": "queue-operation", "operation": "enqueue",
                       "timestamp": "2026-11-06T08:25:21.209Z"}], mode="a")
        rt.between_turns("a", rec, NOW)
        self.assertFalse(rec["awaiting_turn"])


    def test_between_turns_clears_awaiting_for_a_wrapped_prompt_that_ran(self):
        """A delivered prompt that Claude Code recorded as <pasted_content ...> [codeteam] ran: the session's
        awaiting_turn clears, and once its turn has ended it counts as between turns."""
        t0 = dt.datetime(2026, 11, 1, 10, 0, 0, tzinfo=dt.timezone.utc).timestamp()
        d = "/transcripts"
        path = Path(d) / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-01T10:00:00Z", WRAPPED_PROMPT),
                      _record("assistant", "2026-11-01T10:00:02Z", [{"type": "text", "text": "ok"}]),
                      _record("system", "2026-11-01T10:00:03Z", subtype="turn_duration")])
        store = loop.FakeStore()
        rt = make_runtime(FakeTeam(d, ["a"]), log=lambda *_: None, herdr=FakeHerdr({"a": "working"}), store=store)
        rec = {"sid": "s-a", "transcript": str(path), "awaiting_turn": True, "delivered_at": t0}
        self.assertTrue(rt.between_turns("a", rec, NOW))
        self.assertFalse(rec["awaiting_turn"])


    def test_between_turns_clears_awaiting_when_a_delivered_compact_ran(self):
        """A /compact typed between turns is no [codeteam] prompt and joins no queue; Claude Code records it, and
        its output, only when the compaction ends. Those records clear awaiting_turn, and the session is between
        turns again (Orc-Moot #3981: Coord-CorpusKit's /compact at 15:53:50Z was typed twice more and compacted
        twice). A task notification or a tool result after the delivery does not count as the command."""
        t0 = dt.datetime(2026, 11, 12, 15, 53, 50, tzinfo=dt.timezone.utc).timestamp()
        compact = "<command-name>/compact</command-name>\n<command-message>compact</command-message>"
        d = "/transcripts"
        path = Path(d) / "s-a.jsonl"
        _jsonl(path, [_record("user", "2026-11-12T15:50:00Z", "[codeteam] #1 NOTE from Orc to a:\nold"),
                      _record("assistant", "2026-11-12T15:53:49Z", [{"type": "text", "text": "report"}]),
                      _record("system", "2026-11-12T15:53:50Z", subtype="turn_duration")])
        store = loop.FakeStore()
        rt = make_runtime(FakeTeam(d, ["a"]), log=lambda *_: None, herdr=FakeHerdr({"a": "working"}), store=store)
        rec = {"sid": "s-a", "transcript": str(path), "awaiting_turn": True, "delivered_at": t0 + 0.4}
        self.assertTrue(rt.between_turns("a", rec, NOW))
        self.assertTrue(rec["awaiting_turn"])          # still compacting: nothing written yet
        _jsonl(path, [_record("user", "2026-11-12T15:54:00Z", "<task-notification> lead done"),
                      _record("user", "2026-11-12T15:54:01Z",
                              [{"type": "tool_result", "tool_use_id": "t", "content": "x"}]),
                      _record("user", "2026-11-12T15:54:02Z", "skill text", isMeta=True)], mode="a")
        rt.between_turns("a", rec, NOW)
        self.assertTrue(rec["awaiting_turn"])
        _jsonl(path, [
            _record("system", "2026-11-12T15:54:24Z", subtype="compact_boundary",
                    content="Conversation compacted", compactMetadata={"trigger": "manual"}),
            {"type": "user", "timestamp": "2026-11-12T15:54:24Z", "isCompactSummary": True,
             "message": {"role": "user", "content": "This session is being continued"}},
            _record("user", "2026-11-12T15:53:50Z", compact),
            _record("user", "2026-11-12T15:54:24Z", "<local-command-stdout>Compacted</local-command-stdout>"),
        ], mode="a")
        self.assertTrue(rt.between_turns("a", rec, NOW))
        self.assertFalse(rec["awaiting_turn"])


@pytest.mark.parametrize("later, awaiting", [
    pytest.param([("user", "2026-11-06T10:00:01Z", "[codeteam] #1 NOTE from Orc to a:\nnew"),
                  ("system", "2026-11-06T10:00:09Z", None)], False, id="mail-turn-ended"),
    pytest.param([], True, id="only-older-turn-end"),
    pytest.param([("user", "2026-11-06T10:00:01Z", "<task-notification>lead done</task-notification>"),
                  ("system", "2026-11-06T10:00:09Z", None)], True, id="other-turn-ended"),
])
def test_between_turns_awaits_mail_ahead_of_a_queued_refresh(later, awaiting):
    path = Path("/transcripts/s-a.jsonl")
    rows = [("user", "2026-11-06T09:00:00Z", "[codeteam] #9 NOTE from Orc to a:\nold"),
            ("system", "2026-11-06T09:59:00Z", None), *later]
    _jsonl(path, [_record(kind, stamp, text, **({} if text else {"subtype": "turn_duration"}))
                  for kind, stamp, text in rows])
    rt = make_runtime(FakeTeam("/transcripts", ["a"]), log=lambda *_: None, herdr=FakeHerdr({"a": "working"}))
    delivered_at = dt.datetime(2026, 11, 6, 10, 0, tzinfo=dt.timezone.utc).timestamp()
    rec = {"sid": "s-a", "transcript": str(path), "awaiting_turn": True, "delivered_at": delivered_at,
           "last_mids": [1], "refresh_mids": [2], "compacting": False}
    assert rt.between_turns("a", rec, NOW) is True
    assert rec["awaiting_turn"] is awaiting
