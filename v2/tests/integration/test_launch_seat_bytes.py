"""The v2 launch script keeps its original bytes when sharing launch configuration."""
import json
import shlex
import subprocess
from pathlib import Path

import pytest

from dan.model.team import Session
from dan.team.constants import CT_HOME, V2_DIR
from codeteam2.program import open_team, v1

pytestmark = pytest.mark.program


@pytest.mark.parametrize("key,kind", [("alpha", "lane"), ("orc", "staff")])
def test_write_launch_script_bytes(tmp_path, monkeypatch, key, kind):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.delenv("CODETEAM_RC_OFF", raising=False)
    monkeypatch.setattr("uuid.uuid4", lambda: "fixed-sid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "fixture"\nrepo = "{tmp_path}/repo"\nworktree_root = "{tmp_path}/team"\n'
        'repo_name = "fixture"\nbase = "main"\n[[lanes]]\nname = "alpha"\npath = "pkg/alpha"\n'
        '[env]\nREMOVE_ME = "original"\nKEEP_ME = "hello"\n'
        'EXPANDED = "{root}/shared"\n[v2]\nmcp = false\nstatus_lists = true\n'
        '[v2.session_env.alpha]\nREMOVE_ME = ""\nADDED = "overlay"\n'
    )
    team = open_team(manifest)
    (team.home / "team.json").write_text(json.dumps({"lanes": {"alpha": {
        "path": "pkg/alpha", "test": "make check", "owns": ["pkg/a", "pkg/b"]}}}))
    path, sid = team.write_launch_script(Session(key, key, kind, key, tmp_path), first_prompt="First prompt")
    script = path.read_text().replace(str(tmp_path), "<TMP>").replace(str(CT_HOME), "<CT_HOME>")
    script = script.replace(str(V2_DIR).replace(str(CT_HOME), "<CT_HOME>"), "<V2_DIR>")
    script = script.replace(str(v1.CLAUDE_BIN), "<CLAUDE_BIN>")
    words = shlex.split(next(line for line in script.splitlines() if line.startswith("exec ")))
    settings = words[words.index("--settings") + 1]
    # v1's auto mode prose is v1's text, not this test's subject: only its place in the settings is pinned.
    auto = json.dumps(["$defaults"] + list(v1.AUTO_MODE_ENVIRONMENT)).replace(str(CT_HOME), "<CT_HOME>")
    settings = settings.replace(auto, "<AUTO_MODE>")
    location = "workcrews/alpha" if key == "alpha" else "design/Orc-Fixture"
    expected_settings = (
        '{"autoMemoryDirectory": "<TMP>/team/' + location + '/ledger/memory/auto", '
        '"worktree": {"baseRef": "head"}, "statusLine": {"type": "command", "command": '
        '"\'<CT_HOME>/bin/codeteam-statusline\' \'<TMP>/team/team/questions.md\'"}, "promptCacheTtl": "1h", '
        '"autoMode": {"environment": <AUTO_MODE>}}'
    )
    assert settings == expected_settings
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
        f"export GIT_AUTHOR_NAME={display}\nexport GIT_COMMITTER_NAME={display}\nexport CODETEAM_SESSION={key}\n"
        "export CODETEAM_HOME=<CT_HOME>\nexport CODETEAM_MANIFEST=<TMP>/team.toml\n"
        "export CODETEAM_CTX_WINDOW=1000000\nexport CODETEAM_MODEL=''\nexport CODETEAM_EFFORT=''\n"
        "export CODETEAM_RUNTIME=herdr\nexport CODETEAM_BIN=<V2_DIR>/bin/codeteam2\nexport HERDR_AGENT=claude\n"
        f"{extra_env}export MAKEFILES=<CT_HOME>/zone/zone.mk\n"
        'case "${SSH_AUTH_SOCK:-}" in *herdr*|"") s=$(launchctl getenv SSH_AUTH_SOCK 2>/dev/null); '
        '[ -n "$s" ] && export SSH_AUTH_SOCK="$s";; esac\n'
        "export GIT_SSH_COMMAND='/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
        "-o ServerAliveCountMax=4 -o BatchMode=yes'\n"
        'export PATH="<CT_HOME>/bin:<V2_DIR>/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"\n'
        f"exec <CLAUDE_BIN> {agent}--settings <SETTINGS> --add-dir {add_dir} --name {display} "
        f"--append-system-prompt-file <TMP>/team/team/roles/{key}.md --session-id fixed-sid 'First prompt'\n"
    )
    assert sid == "fixed-sid"
    assert script == expected

    # Exercise the generated exports in a real shell at this one program boundary.
    probe = tmp_path / "print-list"
    probe.write_text('#!/bin/bash\nprintf "%s" "${CLAUDE_CODE_TASK_LIST_ID-UNSET}"\n')
    probe.chmod(0o755)
    monkeypatch.setattr(v1, "CLAUDE_BIN", str(probe))
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "dummy"))
    monkeypatch.setenv("CLAUDE_CODE_TASK_LIST_ID", "loop-inherited")
    session = team.session(key)
    session.cwd.mkdir(parents=True, exist_ok=True)
    for enabled, value in [(True, f"fixture-{key}"), (False, "UNSET")]:
        team.cfg["status_lists"] = enabled
        path, _ = team.write_launch_script(session, first_prompt="First prompt")
        assert subprocess.run(["bash", str(path)], capture_output=True, text=True, check=True).stdout == value
