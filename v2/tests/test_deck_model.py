"""Tests for codeteam2.deck.model: the flags and alerts derived from plain session, team and snapshot dicts, and the
alert log. Each flag has a fixture that raises it and one that does not.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import HOUR, MIN, NOW  # noqa: E402


class ModelTests(unittest.TestCase):
    """model.py: pure functions over plain dicts. Each flag has a fixture that raises it and one that does not."""

    def setUp(self):
        from codeteam2.deck import model
        self.m = model
        self.th = dict(model.THRESHOLDS)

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
                "builds": {"queue": {}, "warms": [], "largest": [], "procs": {}},
                "disk_at": None, "alerts": []}

    def _kinds(self, snap, th=None):
        th = th or self.th
        self.m.derive(snap, NOW, th)
        return {a["kind"] for a in self.m.alerts(snap, NOW, th)}

    def test_between_turns_when_working_and_the_turn_has_ended(self):
        flags = self.m.session_flags(self._sess("working", transcript="ended"), NOW, self.th)
        self.assertTrue(flags["between_turns"])

    def test_not_between_turns_while_the_turn_runs_or_the_session_is_idle_or_unknown(self):
        for status, transcript in (("working", "in-turn"), ("idle", "ended"), ("working", "?")):
            with self.subTest(status=status, transcript=transcript):
                flags = self.m.session_flags(self._sess(status, transcript=transcript), NOW, self.th)
                self.assertFalse(flags["between_turns"])

    def test_blocked_session_raises_blocked_with_how_long(self):
        flags = self.m.session_flags(self._sess("blocked", since=NOW - 150), NOW, self.th)
        self.assertTrue(flags["blocked"])
        self.assertEqual(flags["blocked_for_s"], 150)

    def test_working_session_is_not_blocked(self):
        flags = self.m.session_flags(self._sess("working"), NOW, self.th)
        self.assertFalse(flags["blocked"])
        self.assertIsNone(flags["blocked_for_s"])

    def test_held_mail_flags_the_session(self):
        self.assertTrue(self.m.session_flags(self._sess(held=2), NOW, self.th)["held"])

    def test_no_held_mail_does_not_flag_the_session(self):
        self.assertFalse(self.m.session_flags(self._sess(held=0), NOW, self.th)["held"])

    def test_agent_with_no_write_for_13_minutes_and_no_build_is_stalled(self):
        agent = self._agent(last_write=NOW - 13 * MIN)
        flags = self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)
        self.assertTrue(flags["stalled"])

    def test_a_build_in_the_agent_worktree_is_not_a_stall(self):
        agent = self._agent(last_write=NOW - 13 * MIN)
        flags = self.m.agent_flags(agent, [agent], self._sess(), {"/t/wt-a": [4242]}, NOW, self.th)
        self.assertFalse(flags["stalled"])

    def test_a_recent_write_is_not_a_stall(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)["stalled"])

    def test_a_finished_agent_is_not_stalled(self):
        agent = self._agent(finished=True, last_write=NOW - 13 * MIN)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess(), {}, NOW, self.th)["stalled"])

    def test_subagent_waits_on_a_finished_child_when_its_turn_ended_before_the_child_finished(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="ended")
        child = self._agent("c1", finished=True, last_write=NOW - 100, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertTrue(flags["waiting_on_finished_child"])

    def test_parent_still_in_turn_is_not_waiting_on_its_child(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="in-turn")
        child = self._agent("c1", finished=True, last_write=NOW - 100, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertFalse(flags["waiting_on_finished_child"])

    def test_child_finished_before_the_parent_last_wrote_is_not_waiting(self):
        parent = self._agent("p1", last_write=NOW - 600, last_state="ended")
        child = self._agent("c1", finished=True, last_write=NOW - 700, parent="p1")
        flags = self.m.agent_flags(parent, [parent, child], self._sess(), {}, NOW, self.th)
        self.assertFalse(flags["waiting_on_finished_child"])

    def test_session_waits_on_a_finished_child_when_its_turn_ended(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        ended = self._sess("working", transcript="ended", transcript_mtime=NOW - 600, agents=[child])
        self.assertIn("child_finished", self._kinds(self._snap([self._team([ended])])))

    def test_session_in_turn_with_a_finished_child_is_not_waiting(self):
        child = self._agent("c1", finished=True, last_write=NOW - 100)
        in_turn = self._sess("working", transcript="in-turn", transcript_mtime=NOW - 600, agents=[child])
        self.assertNotIn("child_finished", self._kinds(self._snap([self._team([in_turn])])))

    def test_agent_orphaned_when_its_session_has_exited_and_it_is_recent(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertTrue(self.m.agent_flags(agent, [agent], self._sess("absent"), {}, NOW, self.th)["orphan"])

    def test_agent_of_a_working_session_is_not_orphaned(self):
        agent = self._agent(last_write=NOW - 60)
        self.assertFalse(self.m.agent_flags(agent, [agent], self._sess("working"), {}, NOW, self.th)["orphan"])

    def test_blocked_alert_is_raised_past_two_minutes_only(self):
        self.assertIn("blocked", self._kinds(self._snap([self._team([self._sess("blocked", since=NOW - 150)])])))
        self.assertNotIn("blocked", self._kinds(self._snap([self._team([self._sess("blocked", since=NOW - 60)])])))

    def test_held_alert_is_raised_only_with_held_mail(self):
        self.assertIn("held", self._kinds(self._snap([self._team([self._sess(held=2)])])))
        self.assertNotIn("held", self._kinds(self._snap([self._team([self._sess(held=0)])])))

    def test_heartbeat_alert_is_raised_for_an_up_team_only(self):
        self.assertIn("heartbeat", self._kinds(self._snap([self._team(state="up", heartbeat_age_s=90)])))
        self.assertNotIn("heartbeat", self._kinds(self._snap([self._team(state="down", heartbeat_age_s=90)])))

    def test_stalled_alert_is_raised_for_a_silent_subagent(self):
        stalled = self._sess(agents=[self._agent(last_write=NOW - 13 * MIN)])
        quiet = self._sess(agents=[self._agent(last_write=NOW - 60)])
        self.assertIn("stalled", self._kinds(self._snap([self._team([stalled])])))
        self.assertNotIn("stalled", self._kinds(self._snap([self._team([quiet])])))

    def test_disk_low_alert_is_raised_under_50_gb_free(self):
        self.assertIn("disk_low", self._kinds(self._snap(free_gb=30.0)))
        self.assertNotIn("disk_low", self._kinds(self._snap(free_gb=120.0)))

    def test_over_cap_alert_is_raised_past_the_lane_cap(self):
        self.assertIn("over_cap", self._kinds(self._snap([self._team(cap=2, lanes_running=3)])))
        self.assertNotIn("over_cap", self._kinds(self._snap([self._team(cap=2, lanes_running=2)])))

    def test_build_output_alert_follows_the_threshold(self):
        def snap():
            disk = {"size_gb": 1.0, "worktrees": [{"path": "/t/wt-x", "size_gb": 1.0,
                                                   "parts": {"cargo-target": 1.0}}]}
            return self._snap([self._team(disk=disk)])
        self.assertNotIn("build_output", self._kinds(snap()))
        self.assertIn("build_output", self._kinds(snap(), dict(self.th, build_out_alert_gb=0.5)))

    def test_alert_log_keeps_one_line_per_key_with_its_first_seen_time(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        blocked = {"key": "blocked:tessa:Coord-b", "kind": "blocked", "team": "tessa", "session": "Coord-b",
                   "text": "Coord-b blocked", "since": NOW + 60}
        first = log.update([held], NOW)[0]
        second = log.update([held, blocked], NOW + 60)
        self.assertEqual([x["key"] for x in second], ["blocked:tessa:Coord-b", "held:tessa:Coord-a"])
        self.assertEqual(second[1], first)

    def test_alert_log_keeps_an_alert_after_its_condition_clears(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        blocked = {"key": "blocked:tessa:Coord-b", "kind": "blocked", "team": "tessa", "session": "Coord-b",
                   "text": "Coord-b blocked", "since": NOW + 60}
        log.update([held, blocked], NOW + 60)
        after = log.update([blocked], NOW + 120)
        self.assertEqual([x["key"] for x in after], ["blocked:tessa:Coord-b", "held:tessa:Coord-a"])

    def test_alert_log_has_one_line_when_a_key_repeats(self):
        log = self.m.AlertLog()
        held = {"key": "held:tessa:Coord-a", "kind": "held", "team": "tessa", "session": "Coord-a",
                "text": "Coord-a has held mail", "since": NOW}
        self.assertEqual([x["key"] for x in log.update([held, dict(held)], NOW)], ["held:tessa:Coord-a"])


if __name__ == "__main__":
    unittest.main()
