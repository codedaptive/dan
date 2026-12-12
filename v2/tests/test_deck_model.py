"""Tests for the codeteam2.deck.model package: the flags and alerts derived from plain session, team and snapshot
dicts, and the alert log. The flags between_turns, blocked, held, stalled, orphan and waiting_on_finished_child each
have a row that raises them and one that does not; superseded_by has rows that name a successor and rows that do not.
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
                "agents": [], "draft_since": None, "prompt_first_seen": None, "prompt_since": None, "api_error": None,
                "recent": {"tools": [], "messages": []}}
        sess.update(extra)
        return sess

    def _agent(self, agent_id="a1", finished=False, last_write=NOW - 60, parent=None, last_state="in-turn",
               description="", started=NOW - HOUR):
        return {"id": agent_id, "type": "coder", "description": description, "depth": 2, "parent": parent,
                "finished": finished, "worktree": "/t/wt-a", "started": started, "last_write": last_write,
                "last_state": last_state, "tokens": None}

    def _team(self, sessions=(), state="up", heartbeat_age_s=5, cap=None, lanes_running=0):
        return {"name": "tessa", "state": state, "heartbeat_age_s": heartbeat_age_s, "cap": cap,
                "running": len(sessions), "lanes_running": lanes_running, "mail_waiting": 0, "msgs_last_hour": 0,
                "messages": None, "sessions": list(sessions)}

    def _snap(self, teams=(), free_gb=200.0):
        return {"version": 1, "at": NOW, "teams": list(teams), "volume": {"free_gb": free_gb},
                "builds": {"queues": [], "warms": [], "procs": {}}, "alerts": []}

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
            ("permission prompt 12m", {"prompt_since": NOW - 720},
             {"permission_prompt": True, "permission_prompt_for_s": 720, "typing": False}),
            ("first sighting before no clock", {"prompt_first_seen": NOW - 900, "prompt_since": NOW - 60},
             {"permission_prompt": True, "permission_prompt_for_s": 900}),
            ("first sighting only", {"prompt_first_seen": NOW - 900},
             {"permission_prompt": True, "permission_prompt_for_s": 900}),
            ("no permission prompt", {"prompt_since": None},
             {"permission_prompt": False, "permission_prompt_for_s": None}),
            ("draft only", {"draft_since": NOW - 20},
             {"typing": True, "permission_prompt": False, "permission_prompt_for_s": None}),
        ]
        for case, sess, expected in rows:
            with self.subTest(case):
                flags = session_flags(self._sess(**sess), NOW, self.th)
                self.assertEqual({k: flags[k] for k in expected}, expected)

    def test_agent_flags(self):
        stale, recent = NOW - 13 * MIN, NOW - 60
        rows = [
            ("no write 13 min, no build", {"last_write": stale}, None, "working", {}, "stalled", True),
            ("a build in its worktree", {"last_write": stale}, None, "working", {"/t/wt-a": [4242]}, "stalled",
             False),
            ("a recent write", {"last_write": recent}, None, "working", {}, "stalled", False),
            ("no write 13 min, no process list", {"last_write": stale}, None, "working", None, "stalled", False),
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
            ("superseded", {"agent_id": "a1ce00592d20e86a5", "description": "Lead cli-rename-delete",
                            "last_write": stale},
             {"agent_id": "a7c5f6af559dc0bb9", "description": "Lead cli-rename-delete (resume)",
              "started": stale + 31, "last_write": stale + 31, "finished": True},
             "working", {}, None, {"superseded_by": "a7c5f6a", "stalled": False}),
            ("superseded agent with a zit wait", {"agent_id": "a1ce00592d20e86a5",
                                                   "description": "Lead cli-rename-delete", "last_write": stale},
             {"agent_id": "a7c5f6af559dc0bb9", "description": "Lead cli-rename-delete (resume)",
              "started": stale + 31, "last_write": stale + 31, "finished": True},
             "working", {}, None, {"superseded_by": "a7c5f6a", "waiting_on_lock": None,
                                   "lock_holder": None, "stalled": False},
             {"/t/wt-a": {"zone": "zone/deck", "holder": {"pid": 6001,
                                                               "command": "codeteam-land t.toml join wo-b"}}}),
            ("agent with a zit wait", {"last_write": stale}, None, "working", {}, None,
             {"waiting_on_lock": "zone/deck", "lock_holder": {"pid": 6001,
                                                                "command": "codeteam-land t.toml join wo-b"},
              "stalled": False},
             {"/t/wt-a": {"zone": "zone/deck", "holder": {"pid": 6001,
                                                               "command": "codeteam-land t.toml join wo-b"}}}),
            ("no successor", {"description": "Lead cli-rename-delete", "last_write": stale}, None,
             "working", {}, None, {"superseded_by": None, "stalled": True}),
            ("successor started earlier", {"description": "Lead cli-rename-delete", "last_write": stale},
             {"agent_id": "a7c5f6af559dc0bb9", "description": "Lead cli-rename-delete (resume)",
              "started": stale - 1, "finished": True},
             "working", {}, None, {"superseded_by": None, "stalled": True}),
            ("resumed agent superseded by its own resume", {"description": "X (resume)", "last_write": stale},
             {"agent_id": "a7c5f6af559dc0bb9", "description": "X (resume) (resume)",
              "started": stale + 31, "finished": True},
             "working", {}, None, {"superseded_by": "a7c5f6a", "stalled": False}),
        ]
        for case, agent_args, other_args, status, builds, flag, expected, *waits in rows:
            with self.subTest(case):
                agent = self._agent(**agent_args)
                agents = [agent] + ([self._agent(**other_args)] if other_args else [])
                flags = agent_flags(agent, agents, self._sess(status), builds, NOW, self.th,
                                    zit_waits=waits[0] if waits else None)
                expected = {flag: expected} if flag is not None else expected
                self.assertEqual({key: flags[key] for key in expected}, expected)

    def test_derive_raises_alerts(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        rows = [
            ("turn ended, child finished", self._snap([self._team([self._sess(
                "working", transcript="ended", transcript_mtime=NOW - 600, agents=[child])])]),
             {}, "child_finished", True, None),
            ("in turn, child finished", self._snap([self._team([self._sess(
                "working", transcript="in-turn", transcript_mtime=NOW - 600, agents=[child])])]),
             {}, "child_finished", False, None),
            ("blocked 150 s", self._snap([self._team([self._sess("blocked", since=NOW - 150)])]), {}, "blocked",
             True, "Coord-a blocked 2m30s"),
            ("blocked 60 s", self._snap([self._team([self._sess("blocked", since=NOW - 60)])]), {}, "blocked", False, None),
            ("held mail", self._snap([self._team([self._sess(held=2)])]), {}, "held", True, None),
            ("no held mail", self._snap([self._team([self._sess(held=0)])]), {}, "held", False, None),
            ("up team, beat 90 s", self._snap([self._team(state="up", heartbeat_age_s=90)]), {}, "heartbeat", True, None),
            ("down team, beat 90 s", self._snap([self._team(state="down", heartbeat_age_s=90)]), {}, "heartbeat",
             False, None),
            ("silent subagent", self._snap([self._team([self._sess(agents=[self._agent(last_write=NOW - 13 * MIN)])])]),
             {}, "stalled", True, None),
            ("superseded silent lead", self._snap([self._team([self._sess(agents=[
                self._agent("a1ce00592d20e86a5", description="Lead cli-rename-delete", last_write=NOW - 13 * MIN),
                self._agent("a7c5f6af559dc0bb9", description="Lead cli-rename-delete (resume)",
                            started=NOW - 13 * MIN + 31, last_write=NOW - 13 * MIN + 31, finished=True),
            ])])]), {}, "stalled", False, None),
            ("recent subagent", self._snap([self._team([self._sess(agents=[self._agent(last_write=NOW - 60)])])]),
             {}, "stalled", False, None),
            ("30 GiB free", self._snap(free_gb=30.0), {}, "disk_low", True, "free disk 30 GiB"),
            ("120 GiB free", self._snap(free_gb=120.0), {}, "disk_low", False, None),
            ("3 lanes over cap 2", self._snap([self._team(cap=2, lanes_running=3)]), {}, "over_cap", True, None),
            ("2 lanes at cap 2", self._snap([self._team(cap=2, lanes_running=2)]), {}, "over_cap", False, None),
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
