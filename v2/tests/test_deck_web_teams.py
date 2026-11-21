"""The browser build panel's per-team runner counts."""
import unittest

from conftest import integration_only
from deck_support import Elements, call_js, classes, needs_node


@integration_only
@needs_node
class TeamslotWebTests(unittest.TestCase):
    def test_teamslot_web_row_is_after_runner_and_busiest_first(self):
        runner = {"state": "live", "used": 3, "budget": 8, "swap": 0,
                  "teams": {"zeta": {"running": 1, "waiting": 2},
                            "tessera": {"running": 1, "waiting": 0},
                            "moot": {"running": 8, "waiting": 3},
                            "alpha": {"running": 1, "waiting": 2}}}
        markup = call_js("builds.js", "builds", {"queue": {"runner": runner}}, False, 600)
        rows = sorted((el for el in Elements(markup).found if "row" in classes(el)), key=lambda el: el["start"])
        texts = [row["text"] for row in rows]
        runner_index = next(i for i, text in enumerate(texts) if "budget" in text)
        self.assertEqual(texts[runner_index + 1],
                         "teams moot 8 run 3 wait alpha 1 run 2 wait zeta 1 run 2 wait tessera 1 run 0 wait")

    def test_teamslot_web_row_needs_a_live_runner_with_teams(self):
        moot = {"moot": {"running": 8, "waiting": 3}}
        # (case, builds, words the panel's last element shows, words it lacks)
        rows = [
            ("a live runner without teams", {"queue": {"runner": {"state": "live"}}}, ("budget",), ("teams",)),
            ("a live runner with no teams", {"queue": {"runner": {"state": "live", "teams": {}}}}, ("budget",),
             ("teams",)),
        ] + [(f"a {state} runner", {"queue": {"runner": {"state": state, "teams": moot}}, "warms": [{"state": "held"}]},
              ("no live runner",), ("teams", "moot")) for state in ("stale", "none", "?")]
        for case, builds, shows, lacks in rows:
            with self.subTest(case):
                text = Elements(call_js("builds.js", "builds", builds, False, 600)).found[-1]["text"]
                for word in shows:
                    self.assertIn(word, text)
                for word in lacks:
                    self.assertNotIn(word, text)
