"""Tests for the codeteam2.deck.model package: the flags and alerts derived from plain session, team and snapshot
dicts, and the alert log. The flags between_turns, blocked,
held, stalled, orphan and waiting_on_finished_child each have a row that raises them and one that does not.
"""
import unittest

from codeteam2.deck.model.agent_flags import agent_flags
from codeteam2.deck.model.alert_log import AlertLog
from codeteam2.deck.model.alerts import alerts
from codeteam2.deck.model.derive import THRESHOLDS, derive
from codeteam2.deck.model.session_flags import session_flags
from deck_support import HOUR, MIN, NOW

HELD = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
        "text": "Coord-a has held mail", "since": NOW}
BLOCKED = {"key": "blocked:tessa:Coord-b", "kind": "blocked", "team": "tessa", "session": "Coord-b",
           "text": "Coord-b blocked", "since": NOW + 60}


class ModelTests(unittest.TestCase):
    """The model package: pure functions over plain dicts."""

    def setUp(self):
        self.th = dict(THRESHOLDS)

    def _sess(self, status="working", since=NOW - 600, transcript="in-turn", held=0, key="a", **extra):
        sess = {"team": "tessa", "key": key, "name": f"Coord-{key}", "role": "lane", "agent": f"tessa-{key}",
                "cwd": "/t/wt-s", "sid": f"sid-{key}", "herdr": {"status": status, "since": since},
                "transcript_state": transcript, "transcript_mtime": NOW - 60,
                "mail": {"waiting": held, "held": held, "delivered_today": 0, "oldest_waiting_s": None},
                "agents": [], "draft_since": None, "api_error": None, "recent": {"tools": [], "messages": []}}
        sess.update(extra)
        return sess

    def _agent(self, agent_id="a1", finished=False, last_write=NOW - 60, parent=None, last_state="in-turn"):
        return {"id": agent_id, "type": "coder", "description": "", "depth": 2, "parent": parent,
                "finished": finished, "worktree": "/t/wt-a", "started": NOW - HOUR, "last_write": last_write,
                "last_state": last_state, "tokens": None}

    def _team(self, sessions=(), state="up", heartbeat_age_s=5, cap=None, lanes_running=0, disk=None):
        return {"name": "tessa", "state": state, "heartbeat_age_s": heartbeat_age_s, "cap": cap,
                "running": len(sessions), "lanes_running": lanes_running, "mail_waiting": 0, "msgs_last_hour": 0,
                "free_gb": None, "messages": None, "disk": disk, "sessions": list(sessions)}

    def _snap(self, teams=(), free_gb=200.0):
        return {"version": 1, "at": NOW, "teams": list(teams), "volume": {"free_gb": free_gb},
                "builds": {"queues": [], "warms": [], "largest": [], "procs": {}},
                "disk_at": None, "alerts": []}

    def test_session_flags(self):
        # (case, _sess arguments, flags expected among session_flags' result)
        rows = [
            ("working, turn ended", {"status": "working", "transcript": "ended"}, {"between_turns": True}),
            ("working, in turn", {"status": "working", "transcript": "in-turn"}, {"between_turns": False}),
            ("idle, turn ended", {"status": "idle", "transcript": "ended"}, {"between_turns": False}),
            ("working, turn unknown", {"status": "working", "transcript": "?"}, {"between_turns": False}),
            ("blocked 150 s", {"status": "blocked", "since": NOW - 150}, {"blocked": True, "blocked_for_s": 150}),
            ("working", {"status": "working"}, {"blocked": False, "blocked_for_s": None}),
            ("held mail", {"held": 2}, {"held": True}),
            ("no held mail", {"held": 0}, {"held": False}),
        ]
        for case, sess, expected in rows:
            with self.subTest(case):
                flags = session_flags(self._sess(**sess), NOW, self.th)
                self.assertEqual({k: flags[k] for k in expected}, expected)

    def test_agent_flags(self):
        stale, recent = NOW - 13 * MIN, NOW - 60
        # (case, the agent, its child or None, session status, builds by worktree, flag, expected)
        rows = [
            ("no write 13 min, no build", {"last_write": stale}, None, "working", {}, "stalled", True),
            ("a build in its worktree", {"last_write": stale}, None, "working", {"/t/wt-a": [4242]}, "stalled",
             False),
            ("a recent write", {"last_write": recent}, None, "working", {}, "stalled", False),
            ("finished", {"finished": True, "last_write": stale}, None, "working", {}, "stalled", False),
            ("turn ended before the child finished",
             {"agent_id": "p1", "last_write": NOW - 600, "last_state": "ended"},
             {"agent_id": "c1", "finished": True, "last_write": NOW - 100, "parent": "p1"},
             "working", {}, "waiting_on_finished_child", True),
            ("parent still in turn",
             {"agent_id": "p1", "last_write": NOW - 600, "last_state": "in-turn"},
             {"agent_id": "c1", "finished": True, "last_write": NOW - 100, "parent": "p1"},
             "working", {}, "waiting_on_finished_child", False),
            ("child finished before the parent last wrote",
             {"agent_id": "p1", "last_write": NOW - 600, "last_state": "ended"},
             {"agent_id": "c1", "finished": True, "last_write": NOW - 700, "parent": "p1"},
             "working", {}, "waiting_on_finished_child", False),
            ("session exited, recent agent", {"last_write": recent}, None, "absent", {}, "orphan", True),
            ("session working", {"last_write": recent}, None, "working", {}, "orphan", False),
        ]
        for case, agent_args, child_args, status, builds, flag, expected in rows:
            with self.subTest(case):
                agent = self._agent(**agent_args)
                agents = [agent] + ([self._agent(**child_args)] if child_args else [])
                flags = agent_flags(agent, agents, self._sess(status), builds, NOW, self.th)
                self.assertIs(flags[flag], expected)

    def test_derive_raises_alerts(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        build_disk = {"size_gb": 1.0, "worktrees": [{"path": "/t/wt-x", "size_gb": 1.0,
                                                      "parts": {"cargo-target": 1.0}}]}
        # (case, snapshot, threshold overrides, alert kind, raised, expected text or None)
        rows = [
            ("turn ended, child finished", self._snap([self._team([self._sess(
                "working", transcript="ended", transcript_mtime=NOW - 600, agents=[child])])]),
             {}, "child_finished", True, None),
            ("in turn, child finished", self._snap([self._team([self._sess(
                "working", transcript="in-turn", transcript_mtime=NOW - 600, agents=[child])])]),
             {}, "child_finished", False, None),
            ("blocked 150 s", self._snap([self._team([self._sess("blocked", since=NOW - 150)])]), {}, "blocked",
             True, None),
            ("blocked 60 s", self._snap([self._team([self._sess("blocked", since=NOW - 60)])]), {}, "blocked", False, None),
            ("held mail", self._snap([self._team([self._sess(held=2)])]), {}, "held", True, None),
            ("no held mail", self._snap([self._team([self._sess(held=0)])]), {}, "held", False, None),
            ("up team, beat 90 s", self._snap([self._team(state="up", heartbeat_age_s=90)]), {}, "heartbeat", True, None),
            ("down team, beat 90 s", self._snap([self._team(state="down", heartbeat_age_s=90)]), {}, "heartbeat",
             False, None),
            ("silent subagent", self._snap([self._team([self._sess(agents=[self._agent(last_write=NOW - 13 * MIN)])])]),
             {}, "stalled", True, None),
            ("recent subagent", self._snap([self._team([self._sess(agents=[self._agent(last_write=NOW - 60)])])]),
             {}, "stalled", False, None),
            ("30 GiB free", self._snap(free_gb=30.0), {}, "disk_low", True, "free disk 30 GiB"),
            ("120 GiB free", self._snap(free_gb=120.0), {}, "disk_low", False, None),
            ("3 lanes over cap 2", self._snap([self._team(cap=2, lanes_running=3)]), {}, "over_cap", True, None),
            ("2 lanes at cap 2", self._snap([self._team(cap=2, lanes_running=2)]), {}, "over_cap", False, None),
            ("1 GiB build output, default threshold", self._snap([self._team(disk=build_disk)]), {}, "build_output",
             False, None),
            ("1 GiB build output, 0.5 GiB threshold", self._snap([self._team(disk=build_disk)]),
             {"build_out_alert_gb": 0.5}, "build_output", True, "/t/wt-x build output 1.0 GiB"),
        ]
        for case, snap, overrides, kind, raised, expected_text in rows:
            with self.subTest(case):
                th = dict(self.th, **overrides)
                derive(snap, NOW, th)
                matching = [a for a in alerts(snap, NOW, th) if a["kind"] == kind]
                self.assertIs(bool(matching), raised)
                if expected_text is not None:
                    self.assertEqual([a["text"] for a in matching], [expected_text])

    def test_alert_log_update(self):
        # (case, update calls as (alerts, now), the last call's lines): one line per key, newest first, each with
        # the time it was first seen, kept after its condition clears.
        rows = [
            ("a second key arrives", [([HELD], NOW), ([HELD, BLOCKED], NOW + 60)], [BLOCKED, HELD]),
            ("a condition clears", [([HELD, BLOCKED], NOW + 60), ([BLOCKED], NOW + 120)], [BLOCKED, HELD]),
            ("a key repeats", [([HELD, dict(HELD)], NOW)], [HELD]),
        ]
        for case, calls, expected in rows:
            with self.subTest(case):
                log = AlertLog()
                for alerts, now in calls:
                    lines = log.update(alerts, now)
                self.assertEqual(lines, expected)


class SilentAgentTests(unittest.TestCase):
    """derive over a snapshot whose process list is None: a silent subagent is not stalled (no process list says it
    has no build)."""

    def setUp(self):
        from codeteam2.deck import model
        self.m = model

    def test_a_silent_agent_is_not_stalled_when_the_process_list_is_none(self):
        agent = {"id": "s1", "type": "coder", "description": "port", "depth": 1, "parent": None, "finished": False,
                 "worktree": "/t/wt-a", "started": NOW - HOUR, "last_write": NOW - 13 * MIN, "last_state": "in-turn",
                 "tokens": None}
        sess = {"team": "tessa", "key": "a", "name": "Coord-a", "role": "lane", "cwd": "/t/wt-s",
                "herdr": {"status": "working", "since": NOW - 600}, "transcript_state": "in-turn",
                "transcript_mtime": NOW - 60, "mail": None, "draft_since": None, "api_error": None,
                "agents": [agent]}
        team = {"name": "tessa", "state": "up", "heartbeat_age_s": 5, "cap": None, "lanes_running": 0,
                "disk": None, "sessions": [sess]}
        snap = {"version": 1, "at": NOW, "teams": [team], "volume": {"free_gb": 200.0},
                "builds": {"queues": [], "warms": [], "largest": [], "procs": None},
                "disk_at": None, "alerts": []}
        self.m.derive(snap, NOW, dict(self.m.THRESHOLDS))
        self.assertFalse(agent["flags"]["stalled"])
