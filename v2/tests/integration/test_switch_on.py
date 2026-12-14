"""Integration tests for v2's v5.5 launch environment and script compatibility."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from codeteam2 import team as team_module  # noqa: E402
from dan.model.team import Session
from codeteam2.team import Team  # noqa: E402


class SwitchOnTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "launch").mkdir()
        self.t = SimpleNamespace(
            isolate=False, m={}, home=self.root, root=self.root,
            team_file=self.root / "team.json", manifest="/manifest.toml",
            env={"BASE_ONLY": "/x/base.toml", "CUSTOM": "$ROOT/value"},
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

        def install(target, name, **kwargs):
            p = patch.object(target, name, **kwargs)
            result = p.start()
            self.addCleanup(p.stop)
            return result

        self.path_head = install(
            team_module.v1, "session_path_head", create=True,
            return_value=[str(team_module.CT_HOME / "share" / "head"),
                          str(team_module.CT_HOME / "bin")],
        )
        self.base_env = install(team_module.v1, "session_env", create=True,
                                return_value={"FAKE_ONLY": "$ROOT/from-session"})
        install(team_module.v1, "launch_target", return_value=(
            self.root, "Orc-Test", "", self.root / "role.md", "", ""))
        install(team_module.v1, "CLAUDE_BIN", new="claude-test")
        install(team_module.uuid, "uuid4", return_value="00000000-0000-0000-0000-000000000001")

    def test_base_environment_comes_from_session_env_and_is_expanded(self):
        path, _ = self.team.write_launch_script(self.session)
        lines = path.read_text().splitlines()
        self.assertNotIn("export BASE_ONLY=/x/base.toml", lines)
        self.assertIn("export FAKE_ONLY=expanded/from-session", lines)

    def test_path_puts_session_path_head_before_codeteam_bin(self):
        path, _ = self.team.write_launch_script(self.session)
        self.assertIn(
            f'export PATH="{team_module.CT_HOME}/share/head:{team_module.CT_HOME}/bin:'
            f'{team_module.V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"',
            path.read_text().splitlines(),
        )

    def test_v55_script_unsets_only_the_task_list(self):
        self.t.m = {"land": {"v55": True}}
        path, _ = self.team.write_launch_script(self.session)
        lines = path.read_text().splitlines()
        self.assertEqual([line for line in lines if line.startswith("unset ")], ["unset CLAUDE_CODE_TASK_LIST_ID"])
