"""Launch scripts carry only the task list selected for their session."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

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


@pytest.fixture
def launch_case():
    case = LaunchTaskListTests("runTest")
    case.setUp()
    try:
        yield case
    finally:
        case.doCleanups()


@pytest.mark.parametrize("cfg, assistants, key, kind, expected", [
    pytest.param({"status_lists": True}, {"kong": {"role": "guard"}}, "kong", "staff", "UNSET", id="guard"),
    pytest.param({"status_lists": True}, {}, "orc", "staff", "mortar-milestones", id="orc"),
    pytest.param({}, None, "orc", "staff", "UNSET", id="off"),
    pytest.param({"status_lists": True, "session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}}}, {},
                 "orc", "staff", "UNSET", id="empty-overlay"),
    pytest.param({"session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": "own-list"}}}, None,
                 "orc", "staff", "own-list", id="off-overlay"),
])
def test_integration_launched_task_list(launch_case, cfg, assistants, key, kind, expected):
    launch_case.team.cfg.update(cfg)
    if assistants is not None:
        launch_case.t.assistants = assistants
    assert launch_case.launched_task_list(key, kind) == expected


@pytest.mark.parametrize("cfg, assistants, key, kind, expected", [
    pytest.param({"status_lists": True}, {}, "orc", "staff",
                 "export CLAUDE_CODE_TASK_LIST_ID=mortar-milestones", id="orc"),
    pytest.param({"status_lists": True}, {}, "core", "lane",
                 "export CLAUDE_CODE_TASK_LIST_ID=mortar-core", id="lane"),
    pytest.param({"status_lists": True}, {"kong": {"role": "guard"}}, "kong", "staff", None, id="guard"),
    pytest.param({"status_lists": True, "session_env": {"orc": {"CLAUDE_CODE_TASK_LIST_ID": ""}}}, {},
                 "orc", "staff", None, id="empty-overlay"),
    pytest.param({}, None, "orc", "staff", None, id="off-orc"),
    pytest.param({}, None, "core", "lane", None, id="off-lane"),
])
def test_integration_launch_script_task_list(launch_case, cfg, assistants, key, kind, expected):
    launch_case.team.cfg.update(cfg)
    if assistants is not None:
        launch_case.t.assistants = assistants
    lines = launch_case.lines(key, kind)
    if expected is None:
        assert not any(line.startswith("export CLAUDE_CODE_TASK_LIST_ID=") for line in lines)
    else:
        assert expected in lines

