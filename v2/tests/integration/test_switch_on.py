"""Integration tests for v2's v5.5 launch environment and script compatibility."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from codeteam2 import team as team_module  # noqa: E402
from codeteam2.team import Session, Team  # noqa: E402


class SwitchOnTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "launch").mkdir()
        self.t = SimpleNamespace(
            isolate=False, m={}, home=self.root, root=self.root,
            team_file=self.root / "team.json", manifest="/manifest.toml",
            env={"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "$ROOT/value"},
            ledger=lambda name: self.root / "ledger" / name,
            compact_window_of=lambda name: None, effort_of=lambda name: None,
            lane_dir=lambda name: self.root, cmd=lambda verb: f"codeteam {verb}",
            expand=lambda value: value.replace("$ROOT", "expanded"),
            scratchpad=lambda name: self.root / "scratch" / name,
            ex_wt=lambda: self.root,
        )
        self.team = object.__new__(Team)
        self.team.t = self.t
        self.team.cfg = {"mcp": False}
        self.team.dir = self.root
        self.team.product = "Test"
        self.team.retry_watchdog = False
        self.team.team_json = lambda: {}
        self.team.session_env = lambda key: {}
        self.session = Session("orc", "Orc-Test", "staff", "test-orc", self.root)
        self.script = self.root / "launch" / "orc.sh"

        def install(target, name, **kwargs):
            p = patch.object(target, name, **kwargs)
            result = p.start()
            self.addCleanup(p.stop)
            return result

        self.path_head = install(
            team_module.v1, "session_path_head", create=True,
            return_value=[str(team_module.CT_HOME / "share" / "jj-wrapper"),
                          str(team_module.CT_HOME / "bin")],
        )
        self.base_env = install(team_module.v1, "session_env", create=True,
                                return_value={"FAKE_ONLY": "$ROOT/from-session"})
        self.ensure = install(team_module.v1, "ensure_jj_config", create=True)
        install(team_module.v1, "launch_target", return_value=(
            self.root, "Orc-Test", "", self.root / "role.md", "", ""))
        install(team_module.v1, "CLAUDE_BIN", new="claude-test")
        install(team_module.uuid, "uuid4", return_value="00000000-0000-0000-0000-000000000001")

    def test_base_environment_comes_from_session_env_and_is_expanded(self):
        path, _ = self.team.write_launch_script(self.session)
        lines = path.read_text().splitlines()
        self.assertNotIn("export JJ_CONFIG=/x/jj.toml", lines)
        self.assertIn("export FAKE_ONLY=expanded/from-session", lines)

    def test_v55_path_puts_jj_wrapper_before_codeteam_bin(self):
        path, _ = self.team.write_launch_script(self.session)
        self.assertIn(
            f'export PATH="{team_module.CT_HOME}/share/jj-wrapper:{team_module.CT_HOME}/bin:'
            f'{team_module.V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"',
            path.read_text().splitlines(),
        )

    def test_ensure_config_called_once_before_script_is_written(self):
        self.assertFalse(self.script.exists())
        self.ensure.side_effect = lambda t: self.assertFalse(self.script.exists())
        path, _ = self.team.write_launch_script(self.session)
        self.ensure.assert_called_once_with(self.t)
        self.assertTrue(path.is_file())

    def test_ensure_config_failure_leaves_no_launch_script(self):
        self.assertFalse(self.script.exists())
        self.ensure.side_effect = RuntimeError("jj config: cannot write /x")
        with self.assertRaisesRegex(RuntimeError, "jj config: cannot write /x"):
            self.team.write_launch_script(self.session)
        self.ensure.assert_called_once_with(self.t)
        self.assertFalse(self.script.exists())

    def test_v55_overlay_jj_config_is_not_exported(self):
        self.t.m = {"land": {"v55": True}}
        self.team.session_env = lambda key: {"JJ_CONFIG": "/y/jj.toml", "OVERLAY_KEPT": "1"}
        path, _ = self.team.write_launch_script(self.session)
        lines = path.read_text().splitlines()
        self.assertIn("export OVERLAY_KEPT=1", lines)
        self.assertFalse(any(line.startswith("export JJ_CONFIG=") for line in lines))

    def test_v55_script_unsets_jj_config_before_exec(self):
        self.t.m = {"land": {"v55": True}}
        path, _ = self.team.write_launch_script(self.session)
        lines = path.read_text().splitlines()
        self.assertEqual(lines.count("unset JJ_CONFIG"), 1)
        self.assertEqual(lines.index("unset JJ_CONFIG"),
                         next(i for i, line in enumerate(lines) if line.startswith("exec ")) - 1)
