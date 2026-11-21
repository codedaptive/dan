"""Tests for render/visible.py: a halted team's sessions stay out of the cursor, its box and the agents list.
"""
import copy
import unittest

from deck_support import RenderCase, a_team, render_agent, render_session


class RenderHaltedTests(RenderCase):
    """A halted team with sessions: no box, no visible sessions, never under the cursor."""

    def halted_with_sessions(self):
        """render_snapshot with HALTED gamma holding two sessions, one with a subagent (Q-21)."""
        snap = copy.deepcopy(self.snap)
        a_team(snap, "gamma")["sessions"] = [
            render_session("gamma", "orc", "Orc-Gamma", "orc"),
            render_session("gamma", "g", "Coord-g", "lane", agents=[render_agent("g1", description="gjob")])]
        return snap

    def test_a_halted_team_with_sessions_has_no_box_and_no_visible_sessions(self):
        snap = self.halted_with_sessions()
        ids = [sid for sid, _, _ in self.r.visible(snap)]
        self.assertEqual(ids, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"])
        screen = self.screen(snap)
        self.assertNotIn("gamma · 2 sessions", screen)
        row, text, x0 = self.line(self.box(self.rows(snap), "halted"), "gamma")
        self.assertInOrder(text, "■ gamma", "halted")

    def test_the_cursor_never_lands_on_a_halted_teams_session(self):
        snap = self.halted_with_sessions()
        last = len(self.r.visible(snap)) - 1
        for cursor in (0, last - 1, last, last + 1, last + 5):
            for all_agents in (False, True):
                with self.subTest(cursor=cursor, all_agents=all_agents):
                    texts = self.texts(snap, cursor=cursor, all_agents=all_agents)
                    screen = "\n".join(texts)
                    for name in ("Orc-Gamma", "Coord-g", "gjob"):
                        self.assertNotIn(name, screen)
                    marked = [t for t in texts if "▸" in t]
                    self.assertEqual(len(marked), 1, marked)
                    self.assertNotIn("Gamma", marked[0])

    def test_all_agents_lists_none_of_a_halted_teams_agents(self):
        screen = self.screen(self.halted_with_sessions(), all_agents=True)
        self.assertRegex(screen, r"(?<![0-9A-Za-z])2 total")      # not "12 total" (D532, #4564)

    def test_a_down_team_with_sessions_keeps_its_box_and_visible_sessions(self):
        snap = self.halted_with_sessions()
        self.assertIn("beta/kong", [sid for sid, _, _ in self.r.visible(snap)])
        row, text, x0 = self.box(self.rows(snap), "beta · 1 session")[0]
        self.assertIn("down", text)
        self.assertIn("Kong", self.box_text(self.rows(snap, cursor=3), "beta · 1 session"))


if __name__ == "__main__":
    unittest.main()
