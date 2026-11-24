"""The deck page's milestones panel (web/js/milestonesPanel.js) and where renderDeck puts it: one box with a block
per team that carries milestones or task-list lines, whether the team is up, down with no sessions, or HALTED."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_only
from deck_support import BASE_UI, Elements, call_js, classes, needs_node, panel, rows_of

THREE = [
    {"id": "1", "subject": "First", "status": "completed"},
    {"id": "2", "subject": "Second", "status": "in_progress"},
    {"id": "3", "subject": "Third", "status": "pending"},
]


@integration_only
@needs_node
class MilestonesPanelWebTests(unittest.TestCase):
    def test_milestones_panel(self):
        def team(*milestones):
            return [{"name": "alpha", "milestones": [{"id": i, "subject": subject, "status": status}
                                                     for i, subject, status in milestones]}]

        # (case, teams, the panel's row texts or "" for no panel, the glyph and colour of each milestone row)
        rows = [
            ("no lists", [{"name": "alpha"}, {"name": "beta", "milestones": []}], "", None),
            ("no teams", [], "", None),
            ("blocks in the given order", [
                {"name": "beta", "milestones": [{"id": "9", "subject": "Ship", "status": "completed"}]},
                {"name": "gamma"},
                {"name": "alpha", "milestones": THREE},
            ], ["beta 1/1 done", "✓ Ship", "alpha 1/3 done", "✓ First", "◐ Second", "○ Third"], None),
            ("glyph colours", team(("4", "Finished", "completed"), ("2", "Underway", "in_progress"),
                                   ("1", "Waiting", "pending"), ("3", "Unknown", "blocked")),
             ["alpha 1/4 done", "✓ Finished", "◐ Underway", "○ Waiting", "? Unknown"],
             [("✓", "c-green"), ("◐", "c-amber"), ("○", "c-dim"), ("?", "c-amber")]),
            ("object member statuses", team(("1", "Ctor", "constructor"), ("2", "Str", "toString"),
                                            ("3", "Proto", "__proto__"), ("4", "Own", "hasOwnProperty")),
             ["alpha 0/4 done", "? Ctor", "? Str", "? Proto", "? Own"], [("?", "c-amber")] * 4),
            ("an unnamed team", [{"milestones": THREE}], ["? 1/3 done", "✓ First", "◐ Second", "○ Third"], None),
            ("lists with milestones", [{"name": "alpha", "milestones": THREE,
                                        "task_lists": {"summary": ["M1 open 1", "M2 open 2"],
                                                       "exceptions": ["late one", "late two"]}}],
             ["alpha 1/3 done", "✓ First", "◐ Second", "○ Third", "M1 open 1", "M2 open 2", "late one", "late two"],
             None, [(4, "M1 open 1", "c-dim"), (5, "M2 open 2", "c-dim"),
                    (6, "late one", "c-amber"), (7, "late two", "c-amber")]),
            ("lists without milestones", [{"name": "alpha", "task_lists": {"summary": ["M1 open 1"],
                                                                             "exceptions": ["late one"]}}],
             ["alpha", "M1 open 1", "late one"], None,
             [(1, "M1 open 1", "c-dim"), (2, "late one", "c-amber")]),
            ("unavailable lists without milestones", [{"name": "alpha", "task_lists": "?"}],
             ["alpha lists ?"], None, [(0, "lists ?", "c-amber")]),
            ("unavailable lists with milestones", [{"name": "alpha", "milestones": THREE, "task_lists": "?"}],
             ["alpha 1/3 done lists ?", "✓ First", "◐ Second", "○ Third"], None, [(0, "lists ?", "c-amber")]),
            ("escaped list lines", [{"name": "alpha", "task_lists": {"summary": ["<b>summary</b>"],
                                                                       "exceptions": ["<b>exception</b>"]}}],
             ["alpha", "<b>summary</b>", "<b>exception</b>"], None,
             [(1, "<b>summary</b>", "c-dim"), (2, "<b>exception</b>", "c-amber")]),
        ]
        for case, teams, expected, glyphs, *checks in rows:
            with self.subTest(case):
                markup = call_js("milestonesPanel.js", "milestonesPanel", teams)
                if expected == "":
                    self.assertEqual(markup, "")
                    continue
                self.assertIsNotNone(panel(markup, "milestones"))
                found = rows_of(markup)
                self.assertEqual([row["text"] for row in found], expected)
                elements = Elements(markup).found
                for index, text, colour in checks[0] if checks else []:
                    row = found[index]
                    end = row["start"] + len(row["markup"])
                    self.assertTrue(any(row["start"] <= el["start"] < end and el["text"] == text
                                        and colour in classes(el) for el in elements), row["markup"])
                    if "<" in text:
                        self.assertNotIn(text, row["markup"])
                for row, (glyph, colour) in zip(found[1:], glyphs or []):
                    end = row["start"] + len(row["markup"])
                    self.assertTrue(any(row["start"] < el["start"] < end and el["text"] == glyph
                                        and colour in classes(el) for el in elements), row["markup"])

    def test_milestones_panel_team_header(self):
        elements = Elements(call_js("milestonesPanel.js", "milestonesPanel",
                                    [{"name": "alpha", "milestones": THREE}])).found
        self.assertTrue(any(el["text"] == "alpha" and "b" in classes(el) for el in elements))
        self.assertTrue(any(el["text"] == "1/3 done" and "c-dim" in classes(el) for el in elements))

    def test_milestones_panel_escapes_subject_and_name(self):
        markup = call_js("milestonesPanel.js", "milestonesPanel", [{"name": "<i>a</i>", "milestones": [
            {"id": "1", "subject": "<b>x</b>", "status": "pending"},
        ]}])
        elements = Elements(markup).found
        self.assertEqual([row["text"] for row in rows_of(markup)], ["<i>a</i> 0/1 done", "○ <b>x</b>"])
        self.assertNotIn("<b>x</b>", markup)
        self.assertNotIn("<i>a</i>", markup)
        self.assertFalse(any(el["tag"] in ("b", "i") for el in elements))

    def test_team_box_lists_no_milestones(self):
        team = {"name": "alpha", "sessions": [{"key": "orc", "name": "Orc-Alpha"}], "milestones": THREE}
        box = panel(call_js("teamBox.js", "teamBox", team, 0, "", [], False), "team:alpha")
        self.assertIn("Orc-Alpha", box["text"])
        self.assertNotIn("done", box["text"])
        self.assertNotIn("First", box["text"])


@integration_only
@needs_node
class RenderDeckMilestonesTests(unittest.TestCase):
    def test_render_deck_milestones(self):
        alpha = {"name": "alpha", "state": "up", "heartbeat_age_s": 2,
                 "sessions": [{"key": "orc", "name": "Orc-Alpha"}]}
        # (case, teams, the team box that must be absent, the milestones panel's row texts or None for no panel)
        rows = [
            ("a down team's block, without its team box",
             [alpha, {"name": "beta", "state": "down", "sessions": [], "milestones": THREE}], "team:beta",
             ["beta 1/3 done", "✓ First", "◐ Second", "○ Third"]),
            ("a HALTED team's block",
             [{**alpha, "milestones": [{"id": "1", "subject": "Ship", "status": "completed"}]},
              {"name": "gamma", "state": "HALTED", "sessions": [{"key": "orc", "name": "Orc-Gamma"}],
               "milestones": [{"id": "1", "subject": "Wait", "status": "pending"}]}], "team:gamma",
             ["alpha 1/1 done", "✓ Ship", "gamma 0/1 done", "○ Wait"]),
            ("a constructor status",
             [{**alpha, "milestones": [{"id": "1", "subject": "Build it", "status": "constructor"}]}], None,
             ["alpha 0/1 done", "? Build it"]),
            ("no milestones", [alpha, {"name": "beta", "state": "down", "sessions": [], "milestones": []}], None,
             None),
        ]
        for case, teams, no_box, expected in rows:
            with self.subTest(case):
                markup = call_js("deck.js", "renderDeck", {"at": 1000, "teams": teams}, BASE_UI)
                if no_box:
                    self.assertIsNone(panel(markup, no_box))
                box = panel(markup, "milestones")
                if expected is None:
                    self.assertIsNone(box)
                    continue
                self.assertIsNotNone(box)
                self.assertEqual([row["text"] for row in rows_of(box["markup"])], expected)
