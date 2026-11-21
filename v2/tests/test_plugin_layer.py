"""codeteam v2 unit tests: the herdr plugin layer."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace



class PluginTests(unittest.TestCase):
    """The herdr plugin layer: it acts only in a herdr session its teams use, and finds the team."""

    def setUp(self):
        import os
        from unittest import mock
        self.d = tempfile.TemporaryDirectory()
        root = Path(self.d.name)
        (root / "a.toml").write_text('product = "alpha"\n[v2]\nherdr_session = "codeteam"\n')
        (root / "b.toml").write_text('product = "beta"\n')                       # default session: codeteam
        (root / "c.toml").write_text('product = "gamma"\n[v2]\nherdr_session = "other"\n')
        (root / "cfg").mkdir()
        (root / "cfg" / "teams.toml").write_text(
            f'[[team]]\nmanifest = "{root}/a.toml"\nautostart = true\n'
            f'[[team]]\nmanifest = "{root}/b.toml"\n'
            f'[[team]]\nmanifest = "{root}/c.toml"\nautostart = true\n')
        self.env = mock.patch.dict(os.environ, {
            "HERDR_PLUGIN_CONFIG_DIR": str(root / "cfg"), "HERDR_SESSION": "",
            "HERDR_PLUGIN_STATE_DIR": str(root / "state"),
            "HERDR_SOCKET_PATH": "/Users/x/.config/herdr/sessions/codeteam/herdr.sock",
            "HERDR_PLUGIN_CONTEXT_JSON": '{"workspace": {"workspace_id": "w2", "label": "beta"}}'})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.d.cleanup()

    def test_session_and_teams_here(self):
        from codeteam2 import plugin
        self.assertEqual(plugin.herdr_session_name(), "codeteam")
        self.assertEqual([p for _, p, _ in plugin.teams_here()], ["alpha", "beta"])   # not gamma: other session

    def test_focused_team_from_workspace_label(self):
        from codeteam2 import plugin
        self.assertTrue(plugin.focused_team().endswith("b.toml"))

    def test_startup_brings_back_autostart_teams_only(self):
        from unittest import mock
        from codeteam2 import plugin
        calls = []
        with mock.patch.object(plugin, "ct2", lambda *a, **k: calls.append((a, k)) or
                               SimpleNamespace(stdout="ok", stderr="", returncode=0)):
            result = plugin.cmd_startup(None)
        self.assertEqual(len(calls), 1)                     # alpha only: beta is not autostart, gamma elsewhere
        self.assertEqual(calls[0][0][0], "up")
        self.assertIn("--if-was-up", calls[0][0])
        self.assertEqual(result, 0)
        self.assertEqual(calls[0][1]["timeout"], plugin.STARTUP_UP_TIMEOUT_S)

    def test_startup_timeout_reaches_the_subprocess(self):
        from unittest import mock
        from codeteam2 import plugin
        self.assertEqual(plugin.STARTUP_UP_TIMEOUT_S, 900)
        with mock.patch.object(plugin.subprocess, "run",
                               return_value=SimpleNamespace(stdout="ok", stderr="", returncode=0)) as run:
            self.assertEqual(plugin.cmd_startup(None), 0)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(run.call_args.kwargs["timeout"], 900)
            plugin.ct2("status", "x", capture=True)
            self.assertEqual(run.call_count, 2)
            self.assertEqual(run.call_args.kwargs["timeout"], 120)

    def test_startup_goes_on_after_a_failed_up(self):
        from unittest import mock
        from codeteam2 import plugin
        root = Path(self.d.name)
        (root / "delta.toml").write_text('product = "delta"\n[v2]\nherdr_session = "codeteam"\n')
        with (root / "cfg" / "teams.toml").open("a") as f:
            f.write(f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        with mock.patch.object(plugin, "ct2", side_effect=[
                SimpleNamespace(stdout="", stderr="up failed", returncode=1),
                SimpleNamespace(stdout="ok", stderr="", returncode=0)]) as ct2:
            result = plugin.cmd_startup(None)
        self.assertEqual([Path(call.args[1]).name for call in ct2.call_args_list], ["a.toml", "delta.toml"])
        self.assertEqual(result, 1)
        log = (root / "state" / "startup.log").read_text()
        self.assertIn("alpha: failed (exit 1): up failed", log)
        self.assertIn("delta: ok: ok", log)

    def test_startup_log_falls_back_to_home(self):
        import os
        from unittest import mock
        from codeteam2 import plugin
        home = Path(self.d.name) / "home"
        with mock.patch.dict(os.environ, {"HERDR_PLUGIN_STATE_DIR": ""}), \
                mock.patch.object(plugin.Path, "home", return_value=home), \
                mock.patch.object(plugin, "ct2", return_value=SimpleNamespace(stdout="ok", stderr="", returncode=0)):
            self.assertEqual(plugin.cmd_startup(None), 0)
        log = home / ".local" / "state" / "codeteam2" / "plugin-startup.log"
        self.assertTrue(log.is_file())
        self.assertIn("alpha: ok: ok", log.read_text())

    def test_startup_goes_on_when_the_log_is_unwritable(self):
        import contextlib
        import io
        import os
        from unittest import mock
        from codeteam2 import plugin
        root = Path(self.d.name)
        (root / "blocker").write_text("not a directory")
        (root / "delta.toml").write_text('product = "delta"\n[v2]\nherdr_session = "codeteam"\n')
        with (root / "cfg" / "teams.toml").open("a") as f:
            f.write(f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"HERDR_PLUGIN_STATE_DIR": str(root / "blocker" / "state")}), \
                mock.patch.object(plugin, "ct2", return_value=SimpleNamespace(stdout="ok", stderr="", returncode=0)) as ct2, \
                contextlib.redirect_stdout(out):
            result = plugin.cmd_startup(None)
        self.assertEqual([Path(call.args[1]).name for call in ct2.call_args_list], ["a.toml", "delta.toml"])
        self.assertEqual(result, 0)
        self.assertIn("alpha: ok: ok", out.getvalue())
        self.assertIn("delta: ok: ok", out.getvalue())

    def test_startup_goes_on_after_a_team_times_out(self):
        import subprocess
        from unittest import mock
        from codeteam2 import plugin
        root = Path(self.d.name)
        (root / "delta.toml").write_text('product = "delta"\n[v2]\nherdr_session = "codeteam"\n')
        with (root / "cfg" / "teams.toml").open("a") as f:
            f.write(f'[[team]]\nmanifest = "{root}/delta.toml"\nautostart = true\n')
        calls = []

        def up(*args, **kwargs):
            calls.append(args)
            if len(calls) == 1:
                raise subprocess.TimeoutExpired(args, 900)
            return SimpleNamespace(stdout="ok", stderr="", returncode=0)

        with mock.patch.object(plugin, "ct2", side_effect=up):
            result = plugin.cmd_startup(None)
        self.assertEqual([Path(call[1]).name for call in calls], ["a.toml", "delta.toml"])
        self.assertEqual(result, 1)
        log = (root / "state" / "startup.log").read_text()
        self.assertTrue(any("alpha" in line and "failed" in line.lower() for line in log.splitlines()))
        self.assertTrue(any("delta" in line and "ok" in line.lower() for line in log.splitlines()))

    def test_nothing_outside_its_sessions(self):
        import os
        from unittest import mock
        from codeteam2 import plugin
        with mock.patch.dict(os.environ, {"HERDR_SOCKET_PATH": "/Users/x/.config/herdr/herdr.sock"}):
            self.assertEqual(plugin.herdr_session_name(), "default")
            self.assertEqual(plugin.teams_here(), [])
