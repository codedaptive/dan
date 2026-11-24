"""Landing queue line in the terminal and web team boxes."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_only
from deck_support import box_bodies, call_js, needs_node, row_text, rows_of
from codeteam2.deck.render._team_box import _team_box


@integration_only
@needs_node
class DeckLandingLineTests(unittest.TestCase):
    def test_team_boxes_show_landing_line(self):
        cases = [
            ("several waiting", {"review_waiting": 3, "review_oldest_s": 187200, "held": 1,
                                 "promoted_age_s": 720},
             "queue: 3 for review (oldest 2d4h) · 1 held · promoted 12m ago"),
            ("zero waiting", {"review_waiting": 0, "review_oldest_s": 45, "held": 0,
                              "promoted_age_s": 45},
             "queue: 0 for review · 0 held · promoted 45s ago"),
            ("all unknown", {"review_waiting": None, "review_oldest_s": None, "held": None,
                             "promoted_age_s": None},
             "queue: ? for review · ? held · promoted ?"),
            ("promote unknown", {"review_waiting": 1, "review_oldest_s": 11100, "held": 2,
                                 "promoted_age_s": None},
             "queue: 1 for review (oldest 3h05m) · 2 held · promoted ?"),
            ("no landing key", "absent", None),
        ]
        for case, landing, expected in cases:
            team = {"name": "alpha", "state": "up", "sessions": []}
            if landing != "absent":
                team["landing"] = landing
            for view in ("terminal", "web"):
                with self.subTest(case=case, view=view):
                    if view == "terminal":
                        box = _team_box(team, 0, None, 120, False, set())
                        rows = box_bodies([row_text(row) for row in box], "alpha")
                    else:
                        markup = call_js("teamBox.js", "teamBox", team, 0, "", [], False)
                        rows = [row["text"] for row in rows_of(markup)]
                    if expected is None:
                        self.assertFalse(any(row.startswith("queue:") for row in rows), rows)
                    else:
                        self.assertIn(expected, rows)
