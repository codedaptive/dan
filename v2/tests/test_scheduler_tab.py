# codechi:test rit
"""codeteam v2 unit tests: which tab a session's pane goes in (Runtime.tab_of)."""
import unittest
from types import SimpleNamespace

from dan.scheduler.runtime import Runtime


class TabTests(unittest.TestCase):
    def test_orc_and_designer_together_other_staff_apart(self):
        team = SimpleNamespace(data=SimpleNamespace(assistants={"Designer-Moot": {"role": "designer"},
                                                             "Kong": {"role": "guard"}, "Nagatha": {}}))
        rt = Runtime.__new__(Runtime); rt.team = team
        S = lambda k, kind="staff": SimpleNamespace(key=k, kind=kind)
        self.assertEqual(rt.tab_of(S("orc")), "orc")
        self.assertEqual(rt.tab_of(S("Designer-Moot")), "orc")
        self.assertEqual(rt.tab_of(S("Kong")), "staff")
        self.assertEqual(rt.tab_of(S("Nagatha")), "staff")
        self.assertEqual(rt.tab_of(S("NeuronKit", "lane")), "NeuronKit")
