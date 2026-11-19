"""Launch scripts carry only the task list selected for their session."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from codeteam2 import team as team_module  # noqa: E402
from codeteam2.team import Session, Team  # noqa: E402


class LaunchTaskListTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "launch").mkdir()
        self.t = SimpleNamespace(
            isolate=False, m={}, home=self.root, root=self.root, lab=False,
            team_file=self.root / "team.json", manifest="/manifest.toml",
            env={}, ledger=lambda name: self.root / "ledger" / name,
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
        self.team.product = "mortar"
        self.team.retry_watchdog = False
        self.team.team_json = lambda: {"lanes": {"core": {"path": "pkg/core"}}}
        self.team.launch_settings = lambda key, display: {}
        self.team.ctx_env = lambda key, model: {}

        def install(target, name, **kwargs):
            p = patch.object(target, name, **kwargs)
            result = p.start()
            self.addCleanup(p.stop)
            return result

        install(team_module.v1, "session_path_head", create=True, return_value=[])
        install(team_module.v1, "session_env", create=True, return_value={})
        install(team_module.v1, "ensure_jj_config", create=True)
        install(team_module.v1, "launch_target", return_value=(
            self.root, "Test", "", self.root / "role.md", "", ""))
        install(team_module.v1, "lane_wt", return_value=self.root)
        install(team_module.v1, "lane_ledger_dir", return_value=self.root / "ledger" / "core")
        install(team_module.v1, "CLAUDE_BIN", new="claude-test")
        install(team_module.uuid, "uuid4", return_value="00000000-0000-0000-0000-000000000001")

    def lines(self, key, kind):
        session = Session(key, "Test", kind, key, self.root)
        self.team.session = lambda name: session if name == key else None
        path, _ = self.team.write_launch_script(session)
        return path.read_text().splitlines()

    def launched_task_list(self, key, kind):
        fake = self.root / "fake-claude"
        fake.write_text('#!/bin/bash\nprintf "%s" "${CLAUDE_CODE_TASK_LIST_ID-UNSET}"\n')
        fake.chmod(0o755)
        session = Session(key, "Test", kind, key, self.root)
        self.team.session = lambda name: session if name == key else None
        with patch.object(team_module.v1, "CLAUDE_BIN", str(fake)), patch.dict(
            os.environ, {"CLAUDE_CODE_TASK_LIST_ID": "loop-inherited", "SSH_AUTH_SOCK": "/tmp/dummy-sock"}
        ):
            path, _ = self.team.write_launch_script(session)
            return subprocess.run(["bash", str(path)], env=os.environ.copy(),
                                  capture_output=True, text=True, check=True).stdout

    def test_on_guard_clears_inherited_task_list(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {"kong": {"role": "guard"}}
        self.assertEqual(self.launched_task_list("kong", "staff"), "UNSET")

    def test_on_orchestrator_replaces_inherited_task_list(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {}
        self.assertEqual(self.launched_task_list("orc", "staff"), "mortar-milestones")

    def test_off_orchestrator_clears_inherited_task_list(self):
        self.assertEqual(self.launched_task_list("orc", "staff"), "UNSET")

    def test_empty_overlay_clears_inherited_task_list(self):
        self.team.cfg.update(status_lists=True, session_env={"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}})
        self.t.assistants = {}
        self.assertEqual(self.launched_task_list("orc", "staff"), "UNSET")

    def test_off_overlay_replaces_inherited_task_list(self):
        self.team.cfg["session_env"] = {"orc": {"CLAUDE_CODE_TASK_LIST_ID": "own-list"}}
        self.assertEqual(self.launched_task_list("orc", "staff"), "own-list")

    def test_on_orchestrator_exports_milestones(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {}
        self.assertIn("export CLAUDE_CODE_TASK_LIST_ID=mortar-milestones", self.lines("orc", "staff"))

    def test_on_designer_exports_milestones(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {"design": {"role": "designer"}}
        self.assertIn("export CLAUDE_CODE_TASK_LIST_ID=mortar-milestones", self.lines("design", "staff"))

    def test_on_lane_exports_lane_list(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {}
        self.assertIn("export CLAUDE_CODE_TASK_LIST_ID=mortar-core", self.lines("core", "lane"))

    def test_on_guard_staff_has_no_list(self):
        self.team.cfg["status_lists"] = True
        self.t.assistants = {"kong": {"role": "guard"}}
        self.assertFalse(any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=")
                             for line in self.lines("kong", "staff")))

    def test_session_overlay_empty_removes_selected_list(self):
        self.team.cfg.update(status_lists=True, session_env={"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}})
        self.t.assistants = {}
        self.assertFalse(any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=")
                             for line in self.lines("orc", "staff")))

    def test_switch_absent_does_not_read_assistants_or_export(self):
        for key, kind in (("orc", "staff"), ("core", "lane")):
            with self.subTest(key=key):
                self.assertFalse(any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=")
                                     for line in self.lines(key, kind)))

    def test_switch_false_does_not_read_assistants_or_export(self):
        self.team.cfg["status_lists"] = False
        for key, kind in (("orc", "staff"), ("core", "lane")):
            with self.subTest(key=key):
                self.assertFalse(any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=")
                                     for line in self.lines(key, kind)))
