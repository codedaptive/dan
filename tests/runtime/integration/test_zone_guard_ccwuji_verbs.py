# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
from dan.paths.program_name import program_name
import json
import os
from pathlib import Path

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("history,cwd,command,expected", [
    ("ccwuji", "own", "ccwuji status", 0),
    ("ccwuji", "own", 'ccwuji save "fix the thing"', 0),
    ("ccwuji", "own", 'ccwuji save-push "fix the thing"', 0),
    ("ccwuji", "own", 'ccwuji save-push "fix the thing" --path lib/a.py --path lib/b.py --json', 0),
    ("ccwuji", "own", "ccwuji save-push --json", 0),
    ("ccwuji", "own", "ccwuji save-push", 0),
    ("ccwuji", "own", "ccwuji need zone/a.py", 2),
    ("ccwuji", "own", "ccwuji undo", 2),
    ("ccwuji", "own", "ccwuji resolve", 0),
    ("ccwuji", "own", "ccwuji absorb", 0),
    ("ccwuji", "other", "ccwuji status", 2),
    ("ccwuji", "other", 'ccwuji save "fix the thing"', 2),
    ("ccwuji", "other", 'ccwuji save-push "fix the thing"', 2),
    ("ccwuji", "other", "ccwuji need zone/a.py", 2),
    ("ccwuji", "other", "ccwuji undo", 2),
    ("ccwuji", "other", "ccwuji resolve", 2),
    ("ccwuji", "other", "ccwuji absorb", 2),
    ("ccwuji", "other", "ccwuji log", 0),
    ("ccwuji", "other", "ccwuji stats", 0),
    ("ccwuji", "other", "ccwuji help", 0),
    ("ccwuji", "other", "ccwuji --help", 0),
    ("ccwuji", "other", "ccwuji -h", 0),
    ("ccwuji", "other", "ccwuji --version", 0),
    ("ccwuji", "own", "ccwuji join", 2),
    ("ccwuji", "own", "ccwuji snapshot", 2),
    ("ccwuji", "own", "ccwuji folder zone zone p", 2),
    ("ccwuji", "own", "ccwuji sweep", 2),
    ("ccwuji", "own", "ccwuji restore 1 refs/heads/zone/zone", 2),
    ("ccwuji", "own", "ccwuji squash zone", 2),
    ("ccwuji", "own", "ccwuji withdraw", 2),
    ("ccwuji", "own", "ccwuji rereview", 2),
    ("ccwuji", "own", "ccwuji would-merge", 2),
    ("ccwuji", "own", "ccwuji land abc", 2),
    ("ccwuji", "own", "ccwuji commit-files validation/jin --message m", 2),
    ("ccwuji", "own", "ccwuji back-out", 2),
    ("ccwuji", "own", "ccwuji publish", 2),
    ("ccwuji", "own", "ccwuji evidence add approval abc", 2),
    ("ccwuji", "own", "ccwuji after-publish zone", 2),
    ("ccwuji", "own", "ccwuji guard install", 2),
    ("ccwuji", "own", "ccwuji guard-hook pre-push", 2),
    ("ccwuji", "own", "ccwuji init", 2),
    ("ccwuji", "own", "ccwuji bisect", 2),
    ("ccwuji", "own", "ccwuji disk", 2),
    ("ccwuji", "own", "ccwuji install", 2),
    ("ccwuji", "own", "ccwuji uninstall", 2),
    ("ccwuji", "own", "ccwuji frobnicate", 2),
    ("ccwuji", "own", "ccwuji status --actor me", 0),
    ("ccwuji", "own", "ccwuji log --actor me", 0),
    ("ccwuji", "own", "ccwuji save --actor me", 2),
    ("ccwuji", "own", "ccwuji save-push --actor me", 2),
    ("ccwuji", "own", "ccwuji absorb --actor me", 2),
    ("ccwuji", "own", "ccwuji resolve --actor me", 2),
    pytest.param("ccwuji", "zone-record", "ccwuji resolve --actor me", 0, id="zone-record-resolve-actor"),
    pytest.param("ccwuji", "request-record", "ccwuji resolve --actor me", 2, id="request-record-resolve-actor"),
    pytest.param("ccwuji", "zone-record", "ccwuji save --actor me", 2, id="zone-record-save-actor"),
    pytest.param("ccwuji", "zone-record", "ccwuji save-push --actor me", 2, id="zone-record-save-push-actor"),
    pytest.param("ccwuji", "zone-record", "ccwuji absorb --actor me", 2, id="zone-record-absorb-actor"),
    pytest.param("ccwuji", "zone-plain", "ccwuji resolve --actor me", 2, id="zone-no-record-resolve-actor"),
    pytest.param("ccwuji", "zone-plain", "ccwuji resolve", 0, id="zone-no-record-resolve"),
    pytest.param("ccwuji", "zone-plain", "ccwuji status", 0, id="zone-no-record-status"),
    ("ccwuji", "own", "ccwuji save --actor=me", 2),
    ("ccwuji", "own", "ccwuji save-push --actor=me", 2),
    ("ccwuji", "other", "ccwuji log --actor me", 0),
    ("ccwuji", "other", "ccwuji stats --actor me", 0),
    ("ccwuji", "other", "ccwuji help --actor me", 0),
    ("ccwuji", "other", "ccwuji --version --actor me", 0),
    ("ccwuji", "other", "ccwuji --help --actor me", 0),
    ("ccwuji", "other", "ccwuji status --actor me", 2),
    ("ccwuji", "own", "/usr/local/bin/ccwuji join", 2),
    pytest.param("absent", "own", "ccwuji join", 2, id="absent-history-join"),
    pytest.param(
        "ccwuji", "own",
        'codeteam-land M squash hooks -m "hooks: snapshot (a, -docs); ccwuji land/publish/publish-hotfix refused in every session but the integrator\'s own.\n\nFIX-FORWARD: a.py:1 sev 2 \'two checks\' (three now)."',
        0, id="quoted-message-multiline",
    ),
    pytest.param("ccwuji", "own", 'codeteam-land M squash hooks -m "notes; ccwuji land is refused"',
                 0, id="quoted-message-semicolon-land"),
    pytest.param("ccwuji", "own", 'ccwuji save "notes; ccwuji publish is refused"',
                 0, id="save-message-semicolon-publish"),
    pytest.param("ccwuji", "own", 'codeteam-land M squash hooks -m "$(printf %s \'notes: ccwuji land is refused\')"',
                 0, id="quoted-printf-substitution"),
    pytest.param("ccwuji", "own", 'codeteam-land M squash hooks -m "notes: ccwuji land/publish/publish-hotfix refused"',
                 0, id="quoted-message-verbs"),
    pytest.param("ccwuji", "own", "true && ccwuji land abc", 2, id="and-land"),
    pytest.param("ccwuji", "own", "echo $(ccwuji land abc)", 2, id="substitution-land"),
    pytest.param("ccwuji", "own", 'echo "$(ccwuji land abc)"', 2, id="quoted-substitution-land"),
    pytest.param("ccwuji", "own", "true\nccwuji land abc", 2, id="newline-land"),
    pytest.param("ccwuji", "own", 'codeteam-land M squash hooks -m "$(ccwuji land abc)"',
                 2, id="message-substitution-land"),
    pytest.param("ccwuji", "own", 'parallel "ccwuji land abc" ::: x', 2, id="runner-argument-land"),
])
def test_pretool_ccwuji_verbs(run_hook, tmp_path, history, cwd, command, expected):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    other = team / "wo/other/x"
    other.mkdir(parents=True)
    zone = team / "zwt/zone"
    zone.mkdir(parents=True)
    folder = {"own": request, "other": other, "request-record": request,
              "zone-record": zone, "zone-plain": zone}[cwd]
    if cwd in ("request-record", "zone-record"):
        gitdir = home / "gitdir"
        gitdir.mkdir()
        (folder / ".git").write_text(f"gitdir: {gitdir}\n")
        (gitdir / "wuji-folder.json").write_text(json.dumps({"kind": cwd.removesuffix("-record"), "zone": "zone"}))
    (team / "team.toml").write_text('[land]\nhistory = "ccwuji"\n' if history == "ccwuji" else "")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_SWT'): str(team / "workcrews/zone/swt"),
                env_name('CODETEAM_SESSION'): "zone", env_name('CODETEAM_ZONE'): "zone", env_name('CODETEAM_OWNS'): "zone",
                env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(team / "team.toml")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(folder)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    assert bool(result.stderr) == (expected == 2)


@pytest.mark.parametrize("session,command,agent_id,expected", [
    pytest.param("orc", "ccwuji land abc", "", 2, id="orc-land"),
    pytest.param("orc", "ccwuji publish", "", 2, id="orc-publish"),
    pytest.param("orc", "ccwuji publish-hotfix", "", 2, id="orc-publish-hotfix"),
    pytest.param("orc", "ccwuji land --help", "", 0, id="orc-help"),
    pytest.param("orc", "ccwuji status", "", 0, id="orc-status"),
    pytest.param("orc", "ccwuji log", "", 0, id="orc-log"),
    pytest.param("Designer", "ccwuji land abc", "", 2, id="designer-land"),
    pytest.param("Designer", "ccwuji publish", "", 2, id="designer-publish"),
    pytest.param("Designer", "ccwuji publish-hotfix", "", 2, id="designer-publish-hotfix"),
    pytest.param("Designer", "ccwuji land --help", "", 0, id="designer-help"),
    pytest.param("Designer", "ccwuji status", "", 0, id="designer-status"),
    pytest.param("Designer", "ccwuji log", "", 0, id="designer-log"),
    pytest.param("Kong-X", "ccwuji land abc", "", 2, id="kong-land"),
    pytest.param("Kong-X", "ccwuji publish", "", 2, id="kong-publish"),
    pytest.param("Kong-X", "ccwuji publish-hotfix", "", 2, id="kong-publish-hotfix"),
    pytest.param("Kong-X", "ccwuji land --help", "", 0, id="kong-help"),
    pytest.param("Kong-X", "ccwuji status", "", 0, id="kong-status"),
    pytest.param("Kong-X", "ccwuji log", "", 0, id="kong-log"),
    pytest.param("Widget", "ccwuji land abc", "", 2, id="unwalled-land"),
    pytest.param("Widget", "ccwuji publish", "", 2, id="unwalled-publish"),
    pytest.param("Widget", "ccwuji publish-hotfix", "", 2, id="unwalled-publish-hotfix"),
    pytest.param("Widget", "ccwuji land --help", "", 0, id="unwalled-help"),
    pytest.param("Widget", "ccwuji status", "", 0, id="unwalled-status"),
    pytest.param("Widget", "ccwuji log", "", 0, id="unwalled-log"),
    pytest.param("Nagatha", "ccwuji land abc", "", 0, id="integrator-land"),
    pytest.param("Nagatha", "ccwuji publish", "", 0, id="integrator-publish"),
    pytest.param("Nagatha", "ccwuji publish --no-push", "", 0, id="integrator-no-push"),
    pytest.param("Nagatha", "ccwuji land --help", "", 0, id="integrator-help"),
    pytest.param("Nagatha", "ccwuji land abc", "a1", 2, id="integrator-subagent-land"),
    pytest.param("Kong-X", "CODETEAM_SESSION=Nagatha ccwuji land abc", "", 2, id="kong-prefix-land"),
    pytest.param("orc", "ccwuji --key status land abc", "", 2, id="orc-key-value-land"),
    pytest.param("orc", "ccwuji --actor status publish", "", 2, id="orc-actor-value-publish"),
    pytest.param("orc", "ccwuji --key=status --json publish-hotfix", "", 2, id="orc-options-hotfix"),
    pytest.param("orc", "ccwuji -h land abc", "", 0, id="orc-short-help"),
    pytest.param("orc", "ccwuji publish --version", "", 0, id="orc-version"),
])
def test_pretool_ccwuji_landing_sessions(run_hook, tmp_path, session, command, agent_id, expected):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo-Widget"
    repo.mkdir(parents=True)
    manifest = team / "team.toml"
    manifest.write_text(
        'product = "codeteam"\n'
        '[[lanes]]\nname = "Widget"\npath = "."\n'
        '[[assistants]]\nname = "Nagatha"\nagent = "integration-builder"\n'
        '[[assistants]]\nname = "Designer"\nrole = "designer"\nagent = "repo-designer"\n'
    )
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): session})
    if session == "Widget":
        env.update({env_name('CODETEAM_ZONE'): ".", env_name('CODETEAM_SWT'): str(repo)})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    if agent_id:
        payload["agent_id"] = agent_id
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    if expected == 2:
        assert program_name("codeteam-land") in result.stderr
