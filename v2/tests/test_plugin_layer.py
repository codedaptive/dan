# codechi:test rit
"""codeteam v2 unit tests: the herdr plugin layer."""
import dataclasses
from pathlib import Path
import unittest
from unittest import mock

from dan.model.process import Result
from dan.paths.new_stored_names import NEW_STORED
from dan.plugin.cmd_startup import cmd_startup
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
        loop.files.write_text(root / "a.toml", 'product = "alpha"\n[v2]\nherdr_session = "ccdan"\n')
        loop.files.write_text(root / "b.toml", 'product = "beta"\n[v2]\nherdr_session = "ccdan"\n')
        loop.files.write_text(root / "c.toml", 'product = "gamma"\n[v2]\nherdr_session = "other"\n')
        loop.files.ensure_folder(root / "cfg")
        loop.files.write_text(root / "cfg" / "teams.toml",
            f'[[team]]\nmanifest = "{root}/a.toml"\nautostart = true\n'
            f'[[team]]\nmanifest = "{root}/b.toml"\n'
            f'[[team]]\nmanifest = "{root}/c.toml"\nautostart = true\n')
        self.env = {
            "HERDR_PLUGIN_CONFIG_DIR": str(root / "cfg"), "HERDR_SESSION": "",
            "HERDR_PLUGIN_STATE_DIR": str(root / "state"),
            "HERDR_SOCKET_PATH": "/home/x/.config/herdr/sessions/ccdan/herdr.sock",
            "HERDR_PLUGIN_CONTEXT_JSON": '{"workspace": {"workspace_id": "w2", "label": "beta"}}'}
        self.ports = plugin_inputs(environ=self.env)
        self.proc = self.ports.proc

    def test_session_and_teams_here(self):
        self.assertEqual(herdr_session_name(self.ports), "ccdan")
        self.assertEqual([p for _, p, _ in teams_here(self.ports)], ["alpha", "beta"])

    def test_focused_team_from_workspace_label(self):
        self.assertTrue(focused_team(self.ports).endswith("b.toml"))

    def test_startup_brings_back_autostart_teams_only(self):
        calls = []
        with mock.patch("dan.plugin.cmd_startup.ct2", lambda *a, **k: calls.append((a[1:], k)) or
                               Result(0, b"ok")):
            result = cmd_startup(self.ports, None)
        self.assertEqual(len(calls), 1)                     # alpha only: beta is not autostart, gamma elsewhere
        self.assertEqual(calls[0][0][0], "up")
        self.assertIn("--if-was-up", calls[0][0])
        self.assertEqual(result, 0)

    def test_startup_and_ct2_reach_subprocess_without_time_limit(self):
        with mock.patch.object(self.proc, "run",
                               return_value=Result(0, b"ok")) as run:
            self.assertEqual(cmd_startup(self.ports, None), 0)
            ct2(self.ports, "status", "x", capture=True)
            self.assertEqual(run.call_count, 2)
            self.assertEqual([call.kwargs.get("timeout") is None for call in run.call_args_list], [True, True])

    def test_startup_goes_on_after_a_failed_up(self):
        root = loop.root
        loop.files.write_text(root / "delta.toml", 'product = "delta"\n[v2]\nherdr_session = "ccdan"\n')
        loop.files.append(root / "cfg" / "teams.toml", f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        with mock.patch("dan.plugin.cmd_startup.ct2", side_effect=[
                Result(1, stderr=b"up failed"),
                Result(0, b"ok")]) as ct2:
            result = cmd_startup(self.ports, None)
        self.assertEqual([Path(call.args[2]).name for call in ct2.call_args_list], ["a.toml", "delta.toml"])
        self.assertEqual(result, 1)
        log = loop.files.read_text(root / "state" / "startup.log")
        self.assertIn("alpha: failed (exit 1): up failed", log)
        self.assertIn("delta: ok: ok", log)

    def test_startup_log_falls_back_to_home(self):
        home = loop.root / "home"
        self.ports = plugin_inputs(home=home, environ=self.env)
        with mock.patch.dict(self.env, {"HERDR_PLUGIN_STATE_DIR": ""}), \
                mock.patch("dan.plugin.cmd_startup.ct2", return_value=Result(0, b"ok")):
            self.assertEqual(cmd_startup(self.ports, None), 0)
        log = home / ".local" / "state" / "codeteam2" / "plugin-startup.log"
        self.assertTrue(loop.files.info(log).is_file)
        self.assertIn("alpha: ok: ok", loop.files.read_text(log))

    def test_startup_goes_on_when_the_log_is_unwritable(self):
        import contextlib
        import io
        root = loop.root
        loop.files.write_text(root / "blocker", "not a directory")
        loop.files.write_text(root / "delta.toml", 'product = "delta"\n[v2]\nherdr_session = "ccdan"\n')
        loop.files.append(root / "cfg" / "teams.toml", f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        out = io.StringIO()
        with mock.patch.dict(self.env, {"HERDR_PLUGIN_STATE_DIR": str(root / "blocker" / "state")}), \
                mock.patch("dan.plugin.cmd_startup.ct2", return_value=Result(0, b"ok")) as ct2, \
                contextlib.redirect_stdout(out):
            result = cmd_startup(self.ports, None)
        self.assertEqual([Path(call.args[2]).name for call in ct2.call_args_list], ["a.toml", "delta.toml"])
        self.assertEqual(result, 0)
        self.assertIn("alpha: ok: ok", out.getvalue())
        self.assertIn("delta: ok: ok", out.getvalue())

    def test_startup_goes_on_after_up_raises(self):
        root = loop.root
        loop.files.write_text(root / "delta.toml", 'product = "delta"\n[v2]\nherdr_session = "ccdan"\n')
        loop.files.append(root / "cfg" / "teams.toml", f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        calls = []

        def up(*args, **kwargs):
            calls.append(args[1:])
            if len(calls) == 1:
                raise OSError("up could not start")
            return Result(0, b"ok")

        with mock.patch("dan.plugin.cmd_startup.ct2", side_effect=up):
            result = cmd_startup(self.ports, None)
        self.assertEqual([Path(call[1]).name for call in calls], ["a.toml", "delta.toml"])
        self.assertEqual(result, 1)
        log = loop.files.read_text(root / "state" / "startup.log")
        self.assertIn("alpha: failed: up could not start", log)
        self.assertIn("delta: ok: ok", log)

    def test_nothing_outside_its_sessions(self):
        with mock.patch.dict(self.env, {"HERDR_SOCKET_PATH": "/home/x/.config/herdr/herdr.sock"}):
            self.assertEqual(herdr_session_name(self.ports), "default")
            self.assertEqual(teams_here(self.ports), [])

    def test_team_without_herdr_session_uses_stored_name(self):
        root = loop.root
        loop.files.write_text(root / "d.toml", 'product = "delta"\n')
        loop.files.append(root / "cfg" / "teams.toml", f'[[team]]\nmanifest = "{root}/d.toml"\n')
        probe = dataclasses.replace(NEW_STORED, session="probe")
        socket = "/home/x/.config/herdr/sessions/probe/herdr.sock"
        with mock.patch.dict(self.env, {"HERDR_SOCKET_PATH": socket}), \
                mock.patch("dan.plugin.manifest_info.NEW_STORED", probe):
            self.assertEqual([p for _, p, _ in teams_here(self.ports)], ["delta"])
