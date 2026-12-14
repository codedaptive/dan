"""The deck page's visible rows (web/js/visible.js) under node, against render.visible over the same fixture.
Every case needs node, so the class is integration (rule 11) and skips without node."""
import unittest

from conftest import integration_only

from deck_support import call_js, needs_node, snapshot


@integration_only
@needs_node
class VisibleTests(unittest.TestCase):
    def test_visible_matches_render_visible(self):
        from dan.deck.render import render
        for team_filter, expected in ((None, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"]),
                                      ("beta", ["beta/kong"])):
            with self.subTest(team_filter=team_filter):
                self.assertEqual([sid for sid, _, _ in render.visible(snapshot(), team_filter)], expected)
                self.assertEqual([row["id"] for row in call_js("visible.js", "visible", snapshot(), team_filter)],
                                 expected)
