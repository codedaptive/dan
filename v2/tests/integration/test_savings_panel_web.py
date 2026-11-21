"""The savings panel's web rows and its placement in the deck."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_only
from deck_support import BASE_UI, JS, NODE, Elements, call_js, classes, needs_node, snapshot


DAYS = [
    {"day": "2026-11-20", "teams": [
        {"team": "alpha", "total": 1240, "tools": {"ts": 1240}},
        {"team": "beta", "total": -5300, "tools": {"tm": -5300, "mr": 800}},
    ]},
    {"day": "2026-11-19", "teams": []},
]


def rows_of(markup):
    return sorted((el for el in Elements(markup).found if "row" in classes(el)), key=lambda el: el["start"])


def panel(markup, name):
    return next((el for el in Elements(markup).found if el["attrs"].get("data-panel") == name), None)


@integration_only
@needs_node
class SavingsPanelWebTests(unittest.TestCase):
    def test_undefined_is_empty(self):
        self.assertEqual(call_js("savingsPanel.js", "savingsPanel"), "")

    def test_empty_array_is_empty(self):
        self.assertEqual(call_js("savingsPanel.js", "savingsPanel", []), "")

    def test_non_array_is_empty(self):
        for value in (None, {}, "days", 42):
            with self.subTest(value=value):
                self.assertEqual(call_js("savingsPanel.js", "savingsPanel", value), "")

    def test_box_identity_and_title(self):
        markup = call_js("savingsPanel.js", "savingsPanel", DAYS)
        box = panel(markup, "savings")
        self.assertIsNotNone(box)
        title = next(el for el in Elements(box["markup"]).found if "title" in classes(el))
        self.assertEqual(title["text"], "tokens saved (upper bound)")

    def test_day_and_team_rows_in_order_with_missing_tools(self):
        markup = call_js("savingsPanel.js", "savingsPanel", DAYS)
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "2026-11-20",
            "alpha 1.2k ts 1.2k tm - mr -",
            "beta -5.3k ts - tm -5.3k mr 800",
            "2026-11-19",
        ])

    def test_total_colours_follow_sign(self):
        markup = call_js("savingsPanel.js", "savingsPanel", DAYS)
        rows = rows_of(markup)
        for row, text, colour in ((rows[1], "1.2k", "c-green"), (rows[2], "-5.3k", "c-salmon")):
            with self.subTest(total=text):
                self.assertTrue(any(el["text"] == text and colour in classes(el)
                                    for el in Elements(row["markup"]).found), row["markup"])

    def test_rounding_ties_are_half_up(self):
        days = [{"day": "2026-11-20", "teams": [
            {"team": "alpha", "total": 1250, "tools": {"ts": 12.5, "tm": 1250, "mr": 12.5}},
        ]}]
        markup = call_js("savingsPanel.js", "savingsPanel", days)
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "2026-11-20", "alpha 1.3k ts 13 tm 1.3k mr 13",
        ])

    def test_team_names_are_escaped(self):
        days = [{"day": "2026-11-20", "teams": [{"team": "<i>a</i>", "total": 0, "tools": {}}]}]
        markup = call_js("savingsPanel.js", "savingsPanel", days)
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "2026-11-20", "<i>a</i> 0 ts - tm - mr -",
        ])
        self.assertNotIn("<i>a</i>", markup)
        self.assertFalse(any(el["tag"] == "i" for el in Elements(markup).found))

    def test_other_object_keys_are_not_tools(self):
        days = [{"day": "2026-11-20", "teams": [
            {"team": "alpha", "total": 0, "tools": {"constructor": 100, "__proto__": 200}},
        ]}]
        markup = call_js("savingsPanel.js", "savingsPanel", days)
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "2026-11-20", "alpha 0 ts - tm - mr -",
        ])

    def test_inherited_tool_values_are_absent(self):
        script = (f'import {{ savingsPanel }} from {json.dumps((JS / "savingsPanel.js").as_uri())};\n'
                  'const tools = Object.create({ts: 1200, tm: 800, mr: 300});\n'
                  'const days = [{day: "2026-11-20", teams: [{team: "alpha", total: 0, tools}]}];\n'
                  'process.stdout.write(JSON.stringify(savingsPanel(days)));\n')
        done = subprocess.run([NODE, "--input-type=module", "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([row["text"] for row in rows_of(json.loads(done.stdout))], [
            "2026-11-20", "alpha 0 ts - tm - mr -",
        ])

    def test_long_and_missing_names(self):
        days = [{"day": "2026-11-20", "teams": [
            {"team": "abcdefghijklmnop", "total": 0, "tools": {}},
            {"total": 0, "tools": {}},
        ]}]
        markup = call_js("savingsPanel.js", "savingsPanel", days)
        self.assertEqual([row["text"] for row in rows_of(markup)], [
            "2026-11-20", "abcdefghijk… 0 ts - tm - mr -", "? 0 ts - tm - mr -",
        ])


@integration_only
@needs_node
class RenderDeckSavingsTests(unittest.TestCase):
    def test_savings_follows_halted_in_left_column(self):
        snap = {"at": 1000, "teams": [{"name": "alpha", "state": "HALTED", "sessions": []}], "savings": DAYS}
        markup = call_js("deck.js", "renderDeck", snap, BASE_UI)
        elements = Elements(markup).found
        columns = sorted((el for el in elements if el["tag"] == "div" and classes(el) == ["col"]),
                         key=lambda el: el["start"])
        self.assertEqual(len(columns), 2)
        panels = sorted((el for el in Elements(columns[0]["markup"]).found if "data-panel" in el["attrs"]),
                        key=lambda el: el["start"])
        names = [el["attrs"]["data-panel"] for el in panels]
        self.assertIn("halted", names)
        self.assertIn("savings", names)
        self.assertEqual(names.index("savings"), names.index("halted") + 1)

    def test_halted_milestones_and_savings_order_in_left_column(self):
        # Fill the right column with session details so the team panels do not spill into it.
        snap = snapshot()
        snap["teams"] = [snap["teams"][0], snap["teams"][2]]
        snap["teams"][1]["milestones"] = [{"id": "1", "subject": "Ship", "status": "completed"}]
        snap["savings"] = [{"day": "2026-11-20", "teams": [{"team": "alpha", "total": 1, "tools": {}}]}]
        markup = call_js("deck.js", "renderDeck", snap, {**BASE_UI, "allAgents": True})
        columns = sorted((el for el in Elements(markup).found if el["tag"] == "div" and classes(el) == ["col"]),
                         key=lambda el: el["start"])
        self.assertEqual(len(columns), 2)
        panels = sorted((el for el in Elements(columns[0]["markup"]).found if "data-panel" in el["attrs"]),
                        key=lambda el: el["start"])
        names = [el["attrs"]["data-panel"] for el in panels if el["attrs"]["data-panel"] in
                 ("halted", "milestones", "savings")]
        self.assertEqual(names, ["halted", "milestones", "savings"],
                         [[el["attrs"]["data-panel"] for el in sorted(Elements(col["markup"]).found,
                           key=lambda el: el["start"]) if "data-panel" in el["attrs"]] for col in columns])

    def test_no_savings_key_means_no_savings_box(self):
        snap = {"at": 1000, "teams": [{"name": "alpha", "state": "HALTED", "sessions": []}]}
        markup = call_js("deck.js", "renderDeck", snap, BASE_UI)
        self.assertIsNotNone(panel(markup, "halted"))
        self.assertIsNone(panel(markup, "savings"))
