# codechi:test rit
"""build_shown (work order teamslot, decision 7): whether the deck's BUILDS box shows. Unit tests: the pure
function only."""
import unittest

from dan.deck.render.build_shown import build_shown

JOB = {"team": "moot"}


class BuildShownTests(unittest.TestCase):
    def test_the_box_shows_for_any_one_reason(self):
        # (case, running, queued, waits, runner, warms, shown)
        cases = (("nothing at all", [], [], [], {}, [], False),
                 *((f"a {state} runner alone", [], [], [], {"state": state}, [], False)
                   for state in ("stale", "none", "?")),
                 ("running", [JOB], [], [], {}, [], True), ("queued", [], [JOB], [], {}, [], True),
                 ("waits", [], [], [[("waits", "dim")]], {}, [], True), ("live", [], [], [], {"state": "live"}, [], True),
                 ("warms", [], [], [], {}, [{"state": "running"}], True))
        for name, *args, shown in cases:
            with self.subTest(name):
                if shown:
                    self.assertIs(build_shown(*args), True)
                else:
                    self.assertFalse(build_shown(*args))
