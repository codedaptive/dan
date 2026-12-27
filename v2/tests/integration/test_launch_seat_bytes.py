# codechi:test rit
import json
import shlex


import pytest

from dan.model.team import Session
from dan.paths.env_name import env_name
from dan.team.constants import CT_HOME, V2_DIR
from dan.team.team import Team
from dan.testing.team import team_inputs, SAVE_PUSH_OFF


@pytest.mark.parametrize("key,kind", [("alpha", "lane"), ("orc", "staff")])
def test_write_launch_script_bytes(tmp_path, key, kind):
    team = Team(*team_inputs(tmp_path, lanes=["alpha"],
                             manifest={"worktree_root": str(tmp_path / "team"),
                                       "env": {"REMOVE_ME": "original", "KEEP_ME": "hello",
                                               "EXPANDED": "{root}/shared"}},
                             cfg={"status_lists": True, "session_env": {"alpha": {"REMOVE_ME": "", "ADDED": "overlay"}}}), SAVE_PUSH_OFF)
    files = team.ports.files
    files.write_text(team.home / "team.json", json.dumps({"lanes": {"alpha": {
        "path": "pkg/alpha", "test": "make check", "owns": ["pkg/a", "pkg/b"]}}}))
    path, sid = team.write_launch_script(Session(key, key, kind, key, tmp_path), first_prompt="First prompt")
    script = files.read_text(path).replace(str(tmp_path), "<TMP>").replace(str(CT_HOME), "<CT_HOME>")
    script = script.replace(str(V2_DIR).replace(str(CT_HOME), "<CT_HOME>"), "<V2_DIR>")
    script = script.replace("exec claude", "exec <CLAUDE_BIN>")
    words = shlex.split(next(line for line in script.splitlines() if line.startswith("exec ")))
    settings = words[words.index("--settings") + 1]
    auto = json.dumps(["$defaults"] + list(team.ports.seats.environment)).replace(str(tmp_path), "<TMP>").replace(str(CT_HOME), "<CT_HOME>")
    settings = settings.replace(auto, "<AUTO_MODE>")
    location = "workcrews/alpha" if key == "alpha" else "design/Orc-Fixture"
    expected_settings = (
        '{"autoMemoryDirectory": "<TMP>/team/' + location + '/ledger/memory/auto", '
        '"worktree": {"baseRef": "head"}, "statusLine": {"type": "command", "command": '
        '"\'<CT_HOME>/bin/codeteam-statusline\' \'<TMP>/team/team/questions.md\'"}, "promptCacheTtl": "1h", '
        '"autoMode": {"environment": <AUTO_MODE>}}'
    )
    settings_match = settings == expected_settings
    assert settings_match
    script = script.replace(shlex.quote(settings.replace("<AUTO_MODE>", auto)), "<SETTINGS>")
    if key == "alpha":
        display, cwd, extra_env, agent, add_dir = (
            "Coord-alpha", "<TMP>/team/workcrews/alpha/fixture-exchange-alpha/pkg/alpha",
            "export CLAUDE_CODE_TASK_LIST_ID=fixture-alpha\nexport ADDED=overlay\n"
            "export CLAUDE_CODE_RETRY_WATCHDOG=1\nexport CODETEAM_ZONE=pkg/alpha\n"
            "export ZONE_TEST='make check'\nexport CODETEAM_OWNS=pkg/a:pkg/b\n"
            "export CODETEAM_SWT=<TMP>/team/workcrews/alpha/fixture-exchange-alpha\n"
            "export CODETEAM_LEDGER_ROOT=<TMP>/team/workcrews/alpha/fixture-exchange-alpha\n"
            "export CODETEAM_EXCHANGE=<TMP>/team/exchange/fixture-integration-exchange\n",
            "--agent bilby-mid ", "<TMP>/team/workcrews/alpha")
        remove = ""
    else:
        display, cwd, extra_env, agent, add_dir = (
            "Orc-Fixture", "<TMP>/repo", "export CLAUDE_CODE_TASK_LIST_ID=fixture-orc\n"
            "export CLAUDE_CODE_RETRY_WATCHDOG=1\n", "", "<TMP>/team")
        remove = "export REMOVE_ME=original\n"
    expected = (
        f"#!/bin/bash -l\n# codeteam v2 launch script for {display} (written by codeteam2; do not edit)\n"
        f"cd {cwd} || {{ echo 'missing {cwd}'; exit 1; }}\n"
        '[ "$(cat .claude/.gitignore 2>/dev/null)" = \'*\' ] && rm -f .claude/settings.local.json\n'
        f"mkdir -p <TMP>/team/{location}/scratchpad <TMP>/team/{location}/ledger/memory/auto\n"
        "export CLAUDE_CODE_FORK_SUBAGENT=0\nexport BASH_DEFAULT_TIMEOUT_MS=1800000\n"
        "export BASH_MAX_TIMEOUT_MS=3600000\nexport CLAUDE_CODE_NO_FLICKER=1\n"
        f"{remove}export KEEP_ME=hello\n"
        "export EXPANDED=<TMP>/team/shared\n"
        f"export TMPDIR=<TMP>/team/{location}/scratchpad/\n"
        f"export CLAUDE_CODE_TMPDIR=<TMP>/team/{location}/scratchpad\n"
        f"export GIT_AUTHOR_NAME={display}\nexport GIT_COMMITTER_NAME={display}\nexport {env_name('CODETEAM_SESSION')}={key}\n"
        f"export {env_name('CODETEAM_HOME')}=<CT_HOME>\nexport {env_name('CODETEAM_MANIFEST')}=<TMP>/team.toml\n"
        f"export {env_name('CODETEAM_CTX_WINDOW')}=1000000\nexport {env_name('CODETEAM_MODEL')}=''\n"
        f"export {env_name('CODETEAM_EFFORT')}=''\n"
        "export CODETEAM_RUNTIME=herdr\nexport CODETEAM_BIN=<V2_DIR>/bin/codeteam2\nexport HERDR_AGENT=claude\n"
        f"{extra_env}export MAKEFILES=<CT_HOME>/zone/zone.mk\n"
        'case "${SSH_AUTH_SOCK:-}" in *herdr*|"") s=$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null); '
        '[ -n "$s" ] && export SSH_AUTH_SOCK="$s";; esac\n'
        "export GIT_SSH_COMMAND='/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
        "-o ServerAliveCountMax=4 -o BatchMode=yes'\n"
        'export PATH="<CT_HOME>/bin:<V2_DIR>/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"\n'
        f"exec <CLAUDE_BIN> {agent}--settings <SETTINGS> --add-dir {add_dir} --name {display} "
        f"--append-system-prompt-file <TMP>/team/team/roles/{key}.md --session-id 00000000-0000-4000-8000-000000000001 'First prompt'\n"
    )
    assert sid == "00000000-0000-4000-8000-000000000001"
    script_match = script == expected
    assert script_match

    team.cfg["status_lists"] = False
    path, _ = team.write_launch_script(team.session(key), first_prompt="First prompt")
    unset_present = "unset CLAUDE_CODE_TASK_LIST_ID" in files.read_text(path).splitlines()
    assert unset_present
