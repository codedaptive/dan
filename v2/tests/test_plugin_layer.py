# codechi:test rit
"""codeteam v2 unit tests: the herdr plugin layer."""
import unittest
from unittest import mock

from dan.model.process import Result
from dan.plugin.ct2 import ct2
from dan.plugin.focused_team import focused_team
from dan.plugin.herdr_session_name import herdr_session_name
from dan.plugin.teams_here import teams_here
from dan.testing import scheduler as loop
from dan.testing.commands import plugin_inputs


class PluginTests(unittest.TestCase):
    """The herdr plugin layer: it acts only in a herdr session its teams use, and finds the team."""

    def setUp(self):
        root = loop.root
        loop.files.write_text(root / "a.toml", 'product = "alpha"\n[v2]\nherdr_session = "codeteam"\n')
        loop.files.write_text(root / "b.toml", 'product = "beta"\n')
        loop.files.write_text(root / "c.toml", 'product = "gamma"\n[v2]\nherdr_session = "other"\n')
        loop.files.ensure_folder(root / "cfg")
        loop.files.write_text(root / "cfg" / "teams.toml",
            f'[[team]]\nmanifest = "{root}/a.toml"\n'
            f'[[team]]\nmanifest = "{root}/b.toml"\n'
            f'[[team]]\nmanifest = "{root}/c.toml"\n')
        self.env = {
            "HERDR_PLUGIN_CONFIG_DIR": str(root / "cfg"), "HERDR_SESSION": "",
            "HERDR_SOCKET_PATH": "/Users/x/.config/herdr/sessions/codeteam/herdr.sock",
            "HERDR_PLUGIN_CONTEXT_JSON": '{"workspace": {"workspace_id": "w2", "label": "beta"}}'}
        self.ports = plugin_inputs(environ=self.env)

    def test_session_and_teams_here(self):
        self.assertEqual(herdr_session_name(self.ports), "codeteam")
        self.assertEqual([p for _, p in teams_here(self.ports)], ["alpha", "beta"])

    def test_focused_team_from_workspace_label(self):
        self.assertTrue(focused_team(self.ports).endswith("b.toml"))

    def test_ct2_reaches_subprocess_without_time_limit(self):
        with mock.patch.object(self.ports.proc, "run", return_value=Result(0, b"ok")) as run:
            ct2(self.ports, "status", "x", capture=True)
            self.assertEqual(run.call_count, 1)
            self.assertEqual([call.kwargs.get("timeout") is None for call in run.call_args_list], [True])

    def test_nothing_outside_its_sessions(self):
        with mock.patch.dict(self.env, {"HERDR_SOCKET_PATH": "/Users/x/.config/herdr/herdr.sock"}):
            self.assertEqual(herdr_session_name(self.ports), "default")
            self.assertEqual(teams_here(self.ports), [])
