"""codeteam v2 unit tests: which tab a session's pane goes in (Runtime.tab_of)."""
import unittest
from types import SimpleNamespace

from codeteam2.scheduler import Runtime  # noqa: E402


class TabTests(unittest.TestCase):
    def test_orc_and_designer_together_other_staff_apart(self):
        team = SimpleNamespace(t=SimpleNamespace(assistants={"Designer-Moot": {"role": "designer"},
                                                             "Kong": {"role": "guard"}, "Nagatha": {}}))
        rt = Runtime.__new__(Runtime); rt.team = team
        S = lambda k, kind="staff": SimpleNamespace(key=k, kind=kind)
        self.assertEqual(rt.tab_of(S("orc")), "orc")
        self.assertEqual(rt.tab_of(S("Designer-Moot")), "orc")
        self.assertEqual(rt.tab_of(S("Kong")), "staff")
        self.assertEqual(rt.tab_of(S("Nagatha")), "staff")
        self.assertEqual(rt.tab_of(S("NeuronKit", "lane")), "NeuronKit")
