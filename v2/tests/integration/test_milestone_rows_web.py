"""Milestone rows in the deck's browser team box."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_deck_web_page import Elements, call_js, classes, integration_only, needs_node


@integration_only
@needs_node
class MilestoneRowsWebTests(unittest.TestCase):
    def test_milestone_rows_omits_missing_list(self):
        self.assertEqual(call_js("milestoneRows.js", "milestoneRows", {}), "")

    def test_milestone_rows_omits_empty_list(self):
        self.assertEqual(call_js("milestoneRows.js", "milestoneRows", {"milestones": []}), "")

    def test_milestone_rows_header_counts_only_completed(self):
        team = {"milestones": [
            {"id": "1", "subject": "First", "status": "completed"},
            {"id": "2", "subject": "Second", "status": "in_progress"},
            {"id": "3", "subject": "Third", "status": "pending"},
        ]}
        markup = call_js("milestoneRows.js", "milestoneRows", team)
        rows = sorted((el for el in Elements(markup).found if "row" in classes(el)), key=lambda el: el["start"])
        self.assertEqual(rows[0]["text"], "milestones 1/3 done")

    def test_milestone_rows_preserves_order_and_status_glyph_colours(self):
        team = {"milestones": [
            {"id": "4", "subject": "Finished", "status": "completed"},
            {"id": "2", "subject": "Underway", "status": "in_progress"},
            {"id": "1", "subject": "Waiting", "status": "pending"},
            {"id": "3", "subject": "Unknown", "status": "?"},
        ]}
        markup = call_js("milestoneRows.js", "milestoneRows", team)
        elements = Elements(markup).found
        rows = sorted((el for el in elements if "row" in classes(el)), key=lambda el: el["start"])
        self.assertEqual([row["text"] for row in rows], [
            "milestones 1/4 done", "✓ Finished", "◐ Underway", "○ Waiting", "? Unknown",
        ])
        for row, glyph, colour in zip(rows[1:], ("✓", "◐", "○", "?"),
                                      ("c-green", "c-amber", "c-dim", "c-amber")):
            with self.subTest(glyph=glyph):
                end = row["start"] + len(row["markup"])
                self.assertTrue(any(row["start"] < el["start"] < end and el["text"] == glyph
                                    and colour in classes(el) for el in elements), row["markup"])

    def test_milestone_rows_escapes_subject(self):
        markup = call_js("milestoneRows.js", "milestoneRows", {"milestones": [
            {"id": "1", "subject": "<b>x</b>", "status": "pending"},
        ]})
        elements = Elements(markup).found
        rows = sorted((el for el in elements if "row" in classes(el)), key=lambda el: el["start"])
        self.assertEqual(rows[1]["text"], "○ <b>x</b>")
        self.assertNotIn("<b>x</b>", markup)
        self.assertFalse(any(el["tag"] == "b" for el in elements))

    def test_milestone_rows_team_box_places_rows_after_sessions(self):
        team = {"name": "alpha", "sessions": [{"key": "orc", "name": "Orc-Alpha"}],
                "milestones": [{"id": "1", "subject": "Ship the deck panel", "status": "completed"}]}
        markup = call_js("teamBox.js", "teamBox", team, 0, "", [], False)
        elements = Elements(markup).found
        session = next(el for el in elements if el["attrs"].get("data-id") == "alpha/orc")
        rows = sorted((el for el in elements if "row" in classes(el)), key=lambda el: el["start"])
        self.assertEqual([row["text"] for row in rows[-2:]],
                         ["milestones 1/1 done", "✓ Ship the deck panel"])
        self.assertGreaterEqual(rows[-2]["start"], session["start"] + len(session["markup"]))

    def test_milestone_rows_team_box_omits_missing_list(self):
        team = {"name": "alpha", "sessions": [{"key": "orc", "name": "Orc-Alpha"}]}
        markup = call_js("teamBox.js", "teamBox", team, 0, "", [], False)
        box = next(el for el in Elements(markup).found if el["attrs"].get("data-panel") == "team:alpha")
        self.assertIn("Orc-Alpha", box["text"])
        self.assertNotIn("milestones", box["text"])
