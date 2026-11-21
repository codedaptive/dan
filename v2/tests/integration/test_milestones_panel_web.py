"""The deck page's milestones panel (web/js/milestonesPanel.js) and where renderDeck puts it: one box with a block
per team that carries milestones, whether the team is up, down with no sessions, or HALTED."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_only
from deck_support import BASE_UI, Elements, call_js, classes, needs_node

THREE = [
    {"id": "1", "subject": "First", "status": "completed"},
    {"id": "2", "subject": "Second", "status": "in_progress"},
    {"id": "3", "subject": "Third", "status": "pending"},
]


def rows_of(markup):
    return sorted((el for el in Elements(markup).found if "row" in classes(el)), key=lambda el: el["start"])


def panel(markup, name):
    return next((el for el in Elements(markup).found if el["attrs"].get("data-panel") == name), None)


@integration_only
@needs_node
class MilestonesPanelWebTests(unittest.TestCase):
    def test_milestones_panel_empty_without_lists(self):
        teams = [{"name": "alpha"}, {"name": "beta", "milestones": []}]
        self.assertEqual(call_js("milestonesPanel.js", "milestonesPanel", teams), "")

    def test_milestones_panel_empty_without_teams(self):
        self.assertEqual(call_js("milestonesPanel.js", "milestonesPanel", []), "")

    def test_milestones_panel_blocks_in_given_order(self):
        teams = [
            {"name": "beta", "milestones": [{"id": "9", "subject": "Ship", "status": "completed"}]},
            {"name": "gamma"},
            {"name": "alpha", "milestones": THREE},
        ]
        markup = call_js("milestonesPanel.js", "milestonesPanel", teams)
        self.assertIsNotNone(panel(markup, "milestones"))
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "beta 1/1 done", "✓ Ship",
            "alpha 1/3 done", "✓ First", "◐ Second", "○ Third",
        ])

    def test_milestones_panel_title_is_milestones(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "alpha", "milestones": THREE}])
        title = next(el for el in Elements(markup).found if "title" in classes(el))
        self.assertEqual(title["text"], "milestones")

    def test_milestones_panel_header_name_bold(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "alpha", "milestones": THREE}])
        elements = Elements(markup).found
        self.assertTrue(any(el["text"] == "alpha" and "b" in classes(el) for el in elements))
        self.assertTrue(any(el["text"] == "1/3 done" and "c-dim" in classes(el) for el in elements))

    def test_milestones_panel_glyph_colours(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "alpha", "milestones": [
            {"id": "4", "subject": "Finished", "status": "completed"},
            {"id": "2", "subject": "Underway", "status": "in_progress"},
            {"id": "1", "subject": "Waiting", "status": "pending"},
            {"id": "3", "subject": "Unknown", "status": "blocked"},
        ]}])
        elements = Elements(markup).found
        rows = rows_of(markup)
        self.assertEqual([row["text"] for row in rows],
                         ["alpha 1/4 done", "✓ Finished", "◐ Underway", "○ Waiting", "? Unknown"])
        for row, glyph, colour in zip(rows[1:], ("✓", "◐", "○", "?"), ("c-green", "c-amber", "c-dim", "c-amber")):
            with self.subTest(glyph=glyph):
                end = row["start"] + len(row["markup"])
                self.assertTrue(any(row["start"] < el["start"] < end and el["text"] == glyph
                                    and colour in classes(el) for el in elements), row["markup"])

    def test_milestones_panel_object_member_statuses_show_question_mark(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "alpha", "milestones": [
            {"id": "1", "subject": "Ctor", "status": "constructor"},
            {"id": "2", "subject": "Str", "status": "toString"},
            {"id": "3", "subject": "Proto", "status": "__proto__"},
            {"id": "4", "subject": "Own", "status": "hasOwnProperty"},
        ]}])
        elements = Elements(markup).found
        rows = rows_of(markup)
        self.assertEqual([row["text"] for row in rows], ["alpha 0/4 done", "? Ctor", "? Str", "? Proto", "? Own"])
        for row in rows[1:]:
            with self.subTest(row=row["text"]):
                end = row["start"] + len(row["markup"])
                self.assertTrue(any(row["start"] < el["start"] < end and el["text"] == "?"
                                    and "c-amber" in classes(el) for el in elements), row["markup"])

    def test_milestones_panel_escapes_subject_and_name(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "<i>a</i>", "milestones": [
            {"id": "1", "subject": "<b>x</b>", "status": "pending"},
        ]}])
        elements = Elements(markup).found
        self.assertEqual([row["text"] for row in rows_of(markup)], ["<i>a</i> 0/1 done", "○ <b>x</b>"])
        self.assertNotIn("<b>x</b>", markup)
        self.assertNotIn("<i>a</i>", markup)
        self.assertFalse(any(el["tag"] in ("b", "i") for el in elements))

    def test_milestones_panel_unnamed_team_shows_question_mark(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"milestones": THREE}])
        self.assertEqual(rows_of(markup)[0]["text"], "? 1/3 done")

    def test_team_box_no_longer_lists_milestones(self):
        team = {"name": "alpha", "sessions": [{"key": "orc", "name": "Orc-Alpha"}], "milestones": THREE}
        box = panel(call_js("teamBox.js", "teamBox", team, 0, "", [], False), "team:alpha")
        self.assertIn("Orc-Alpha", box["text"])
        self.assertNotIn("done", box["text"])
        self.assertNotIn("First", box["text"])


@integration_only
@needs_node
class RenderDeckMilestonesTests(unittest.TestCase):
    def render(self, teams):
        return call_js("deck.js", "renderDeck", {"at": 1000, "teams": teams}, BASE_UI)

    def test_render_deck_down_team_block_without_team_box(self):
        markup = self.render([
            {"name": "alpha", "state": "up", "heartbeat_age_s": 2, "sessions": [{"key": "orc", "name": "Orc-Alpha"}]},
            {"name": "beta", "state": "down", "sessions": [], "milestones": THREE},
        ])
        self.assertIsNone(panel(markup, "team:beta"))
        box = panel(markup, "milestones")
        self.assertIsNotNone(box)
        self.assertEqual([row["text"] for row in rows_of(box["markup"])],
                         ["beta 1/3 done", "✓ First", "◐ Second", "○ Third"])

    def test_render_deck_halted_team_block_shows(self):
        markup = self.render([
            {"name": "alpha", "state": "up", "heartbeat_age_s": 2, "sessions": [{"key": "orc", "name": "Orc-Alpha"}],
             "milestones": [{"id": "1", "subject": "Ship", "status": "completed"}]},
            {"name": "gamma", "state": "HALTED", "sessions": [{"key": "orc", "name": "Orc-Gamma"}],
             "milestones": [{"id": "1", "subject": "Wait", "status": "pending"}]},
        ])
        self.assertIsNone(panel(markup, "team:gamma"))
        box = panel(markup, "milestones")
        self.assertEqual([row["text"] for row in rows_of(box["markup"])],
                         ["alpha 1/1 done", "✓ Ship", "gamma 0/1 done", "○ Wait"])

    def test_render_deck_constructor_status_still_renders(self):
        markup = self.render([
            {"name": "alpha", "state": "up", "heartbeat_age_s": 2, "sessions": [{"key": "orc", "name": "Orc-Alpha"}],
             "milestones": [{"id": "1", "subject": "Build it", "status": "constructor"}]},
        ])
        box = panel(markup, "milestones")
        self.assertIsNotNone(box)
        self.assertEqual([row["text"] for row in rows_of(box["markup"])], ["alpha 0/1 done", "? Build it"])

    def test_render_deck_without_milestones_has_no_panel(self):
        markup = self.render([
            {"name": "alpha", "state": "up", "heartbeat_age_s": 2, "sessions": [{"key": "orc", "name": "Orc-Alpha"}]},
            {"name": "beta", "state": "down", "sessions": [], "milestones": []},
        ])
        self.assertIsNone(panel(markup, "milestones"))
