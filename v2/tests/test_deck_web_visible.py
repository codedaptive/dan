"""The deck page's visible rows (web/js/visible.js) under node, against render.visible over the same fixture.
Every case needs node, so the class is integration (rule 11) and skips without node."""
import sys
import unittest
from pathlib import Path

from conftest import integration_only

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deck_support import call_js, needs_node, snapshot  # noqa: E402


@integration_only
@needs_node
class VisibleTests(unittest.TestCase):
    def test_visible_matches_render_visible(self):
        from codeteam2.deck import render
        for team_filter, expected in ((None, ["alpha/orc", "alpha/a", "alpha/b", "beta/kong"]),
                                      ("beta", ["beta/kong"])):
            with self.subTest(team_filter=team_filter):
                self.assertEqual([sid for sid, _, _ in render.visible(snapshot(), team_filter)], expected)
                self.assertEqual([row["id"] for row in call_js("visible.js", "visible", snapshot(), team_filter)],
                                 expected)


if __name__ == "__main__":
    unittest.main()
