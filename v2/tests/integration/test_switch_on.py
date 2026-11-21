"""Integration tests for v2's v5.5 launch environment and script compatibility."""
import shlex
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
        self.team.launch_settings = lambda key, display: {}
        self.team.ctx_env = lambda key, model: {}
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

    def test_v55_off_script_keeps_original_commands_and_environment(self):
        self.path_head.return_value = [str(team_module.CT_HOME / "bin")]
        self.base_env.return_value = {**team_module.v1.SESSION_ENV_DEFAULTS, **self.t.env}
        expected = """#!/bin/bash -l
# codeteam v2 launch script for Orc-Test (written by codeteam2; do not edit)
cd <TEMP> || { echo 'missing <TEMP>'; exit 1; }
[ "$(cat .claude/.gitignore 2>/dev/null)" = '*' ] && rm -f .claude/settings.local.json
mkdir -p <TEMP>/scratch/orc <TEMP>/ledger/orc/memory/auto
export CLAUDE_CODE_FORK_SUBAGENT=0
export BASH_DEFAULT_TIMEOUT_MS=1800000
export BASH_MAX_TIMEOUT_MS=3600000
export CLAUDE_CODE_NO_FLICKER=1
export JJ_CONFIG=/x/jj.toml
export CUSTOM=expanded/value
export TMPDIR=<TEMP>/scratch/orc/
export CLAUDE_CODE_TMPDIR=<TEMP>/scratch/orc
export GIT_AUTHOR_NAME=Orc-Test
export GIT_COMMITTER_NAME=Orc-Test
export CODETEAM_SESSION=orc
export CODETEAM_HOME=<CT_HOME>
export CODETEAM_MANIFEST=/manifest.toml
export CODETEAM_RUNTIME=herdr
export CODETEAM_BIN=<V2_DIR>/bin/codeteam2
export HERDR_AGENT=claude
export MAKEFILES=<CT_HOME>/zone/zone.mk
case "${SSH_AUTH_SOCK:-}" in *herdr*|"") s=$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null); [ -n "$s" ] && export SSH_AUTH_SOCK="$s";; esac
export GIT_SSH_COMMAND='/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes'
export PATH="<CT_HOME>/bin:<V2_DIR>/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"
unset CLAUDE_CODE_TASK_LIST_ID
exec claude-test --settings '{}' --add-dir <TEMP> --name Orc-Test --append-system-prompt-file <TEMP>/role.md --session-id 00000000-0000-0000-0000-000000000001 'You are Orc-Test, part of team Test, running on codeteam v2 (herdr). Your role file is appended to your system prompt. Messages from the team arrive only as prompts that begin with [codeteam], delivered when your turn ends; you need no watcher, and `watch` only says whether mail is waiting. You reply and report with the say command your role file names. When the work is done, or waiting on someone else, end your turn.'
"""
        expected = (expected.replace("<TEMP>", str(self.root))
                    .replace("<CT_HOME>", str(team_module.CT_HOME))
                    .replace("<V2_DIR>", str(team_module.V2_DIR)))
        path, _ = self.team.write_launch_script(self.session)
        actual_lines, expected_lines = path.read_text().splitlines(), expected.splitlines()
        self.assertEqual(actual_lines[0], expected_lines[0])
        self.assertEqual(actual_lines[2:-1], expected_lines[2:-1])
        actual_command = shlex.split(actual_lines[-1])
        self.assertEqual(actual_command[:-1], shlex.split(expected_lines[-1])[:-1])
        self.assertIn("[codeteam]", actual_command[-1])
        self.assertIn("say", actual_command[-1].split())
        self.assertIn("`watch`", actual_command[-1])
