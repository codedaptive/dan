# codechi:test rit
import json
import os
from pathlib import Path

import pytest

from test_zone_guard_run_hook import _assert_ccwuji_session, run_hook


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.mark.parametrize("history,cwd,command,expected", [
    ("ccwuji", "own", "ccwuji status", 0),
    ("ccwuji", "own", 'ccwuji save "fix the thing"', 0),
    ("ccwuji", "own", "ccwuji need zone/a.py", 2),
    ("ccwuji", "own", "ccwuji undo", 2),
    ("ccwuji", "own", "ccwuji resolve", 0),
    ("ccwuji", "own", "ccwuji absorb", 0),
    ("ccwuji", "other", "ccwuji status", 2),
    ("ccwuji", "other", 'ccwuji save "fix the thing"', 2),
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
    pytest.param("ccwuji", "own", "ccwuji promote", 2, id="lane-promote"),
    pytest.param("ccwuji", "own", "ccwuji push develop-2.x", 2, id="lane-push"),
    pytest.param("ccwuji", "own", "ccwuji --key --version land abc", 2, id="lane-key-version-land"),
    pytest.param("ccwuji", "own", "ccwuji --actor --version promote", 2, id="lane-actor-version-promote"),
    pytest.param("ccwuji", "own", "ccwuji backup", 2, id="lane-backup"),
    pytest.param("ccwuji", "own", "ccwuji restore-backup", 2, id="lane-restore-backup"),
    pytest.param("ccwuji", "own", "ccwuji save-push", 2, id="lane-save-push"),
    pytest.param("ccwuji", "own", "ccwuji uninit", 2, id="lane-uninit"),
    pytest.param("ccwuji", "own", "ccwuji zone", 2, id="lane-zone"),
    pytest.param("ccwuji", "own", "ccwuji --zone x land", 2, id="lane-unknown-option-land"),
    ("ccwuji", "own", "ccwuji frobnicate", 2),
    ("ccwuji", "own", "ccwuji status --actor me", 0),
    ("ccwuji", "own", "ccwuji log --actor me", 0),
    ("ccwuji", "own", "ccwuji save --actor me", 2),
    ("ccwuji", "own", "ccwuji absorb --actor me", 2),
    ("ccwuji", "own", "ccwuji resolve --actor me", 2),
    pytest.param("ccwuji", "zone-record", "ccwuji resolve --actor me", 0, id="zone-record-resolve-actor"),
    pytest.param("ccwuji", "request-record", "ccwuji resolve --actor me", 2, id="request-record-resolve-actor"),
    pytest.param("ccwuji", "zone-record", "ccwuji save --actor me", 2, id="zone-record-save-actor"),
    pytest.param("ccwuji", "zone-record", "ccwuji absorb --actor me", 2, id="zone-record-absorb-actor"),
    pytest.param("ccwuji", "zone-plain", "ccwuji resolve --actor me", 2, id="zone-no-record-resolve-actor"),
    pytest.param("ccwuji", "zone-plain", "ccwuji resolve", 0, id="zone-no-record-resolve"),
    pytest.param("ccwuji", "zone-plain", "ccwuji status", 0, id="zone-no-record-status"),
    ("ccwuji", "own", "ccwuji save --actor=me", 2),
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
def test_pretool_ccwuji_verbs(tmp_path, history, cwd, command, expected):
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
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(folder)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == expected
    assert bool(result.stderr) == (expected == 2)
    if command in ("ccwuji promote", "ccwuji backup", "ccwuji restore-backup", "ccwuji save-push",
                   "ccwuji uninit", "ccwuji zone", "ccwuji --zone x land", "ccwuji push develop-2.x",
                   "ccwuji --key --version land abc", "ccwuji --actor --version promote"):
        assert "codeteam-land" in result.stderr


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
    pytest.param("Nagatha", "ccwuji publish-hotfix", "", 0, id="integrator-publish-hotfix"),
    pytest.param("Nagatha", "ccwuji land --help", "", 0, id="integrator-help"),
    pytest.param("Nagatha", "ccwuji land abc", "a1", 2, id="integrator-subagent-land"),
    pytest.param("Nagatha", "ccwuji publish", "a1", 2, id="integrator-subagent-publish"),
    pytest.param("Nagatha", "ccwuji publish-hotfix", "a1", 2, id="integrator-subagent-publish-hotfix"),
    pytest.param("Kong-X", "CODETEAM_SESSION=Nagatha ccwuji land abc", "", 2, id="kong-prefix-land"),
    pytest.param("orc", "ccwuji --key status land abc", "", 2, id="orc-key-value-land"),
    pytest.param("orc", "ccwuji --actor status publish", "", 2, id="orc-actor-value-publish"),
    pytest.param("orc", "ccwuji --key=status --json publish-hotfix", "", 2, id="orc-options-hotfix"),
    pytest.param("orc", "ccwuji -h land abc", "", 0, id="orc-short-help"),
    pytest.param("orc", "ccwuji publish --version", "", 2, id="orc-version"),
    pytest.param("orc", "ccwuji squash z --message --version", "", 2, id="orc-message-version-squash"),
    pytest.param("orc", "ccwuji --json --version", "", 0, id="orc-json-version"),
    pytest.param("orc", "ccwuji --key --help land abc", "", 0, id="orc-key-help-land"),
    pytest.param("orc", "ccwuji --actor -h promote", "", 0, id="orc-actor-short-help-promote"),
    pytest.param("orc", "ccwuji --key --version land abc", "", 2, id="orc-key-version-land"),
])
def test_pretool_ccwuji_landing_sessions(tmp_path, session, command, agent_id, expected):
    _assert_ccwuji_session(tmp_path, session, command, agent_id, expected)


@pytest.mark.parametrize("session", ["orc", "Designer", "Kong-X", "Nagatha"])
@pytest.mark.parametrize("agent_id", ["", "a1"], ids=["session", "subagent"])
@pytest.mark.parametrize("command,expected", [
    pytest.param("ccwuji promote", 2, id="promote"),
    pytest.param("ccwuji push develop-2.x", 2, id="push"),
    pytest.param("ccwuji --key --version squash", 2, id="key-version-squash"),
    pytest.param("ccwuji --actor --version promote", 2, id="actor-version-promote"),
    pytest.param("ccwuji back-out", 2, id="back-out"),
    pytest.param("ccwuji squash", 2, id="squash"),
    pytest.param("ccwuji withdraw", 2, id="withdraw"),
    pytest.param("ccwuji join", 2, id="join"),
    pytest.param("ccwuji need", 2, id="need"),
    pytest.param("ccwuji folder", 2, id="folder"),
    pytest.param("ccwuji snapshot", 2, id="snapshot"),
    pytest.param("ccwuji would-merge", 2, id="would-merge"),
    pytest.param("ccwuji rereview", 2, id="rereview"),
    pytest.param("ccwuji commit-files", 2, id="commit-files"),
    pytest.param("ccwuji evidence add", 2, id="evidence-add"),
    pytest.param("ccwuji bisect", 2, id="bisect"),
    pytest.param("ccwuji backup", 2, id="backup"),
    pytest.param("ccwuji restore-backup", 2, id="restore-backup"),
    pytest.param("ccwuji after-publish", 2, id="after-publish"),
    pytest.param("ccwuji save-push", 2, id="save-push"),
    pytest.param("ccwuji undo", 2, id="undo"),
    pytest.param("ccwuji uninit", 2, id="uninit"),
    pytest.param("ccwuji zone", 2, id="zone"),
    pytest.param("ccwuji guard install", 2, id="guard-install"),
    pytest.param("ccwuji guard-hook", 2, id="guard-hook"),
    pytest.param("ccwuji sweep", 2, id="sweep"),
    pytest.param("ccwuji restore", 2, id="restore"),
    pytest.param("ccwuji install", 2, id="install"),
    pytest.param("ccwuji uninstall", 2, id="uninstall"),
    pytest.param("ccwuji init", 2, id="init"),
    pytest.param("ccwuji --zone x land", 2, id="unknown-option-land"),
    pytest.param("ccwuji --zone x status", 2, id="unknown-option-status"),
    pytest.param("ccwuji status", 0, id="status"),
    pytest.param("ccwuji log", 0, id="log"),
    pytest.param("ccwuji stats", 0, id="stats"),
    pytest.param("ccwuji help", 0, id="help"),
    pytest.param("ccwuji overlap", 0, id="overlap"),
    pytest.param("ccwuji disk", 0, id="disk"),
    pytest.param("ccwuji guard status", 0, id="guard-status"),
    pytest.param("ccwuji evidence list", 0, id="evidence-list"),
    pytest.param("ccwuji --json status", 0, id="json-status"),
    pytest.param("ccwuji save --actor me", 2, id="save-actor"),
    pytest.param("ccwuji absorb --actor=me", 2, id="absorb-actor-joined"),
    pytest.param("ccwuji resolve --actor me", 2, id="resolve-actor"),
    pytest.param("ccwuji --actor me save", 2, id="global-actor-save"),
    pytest.param('ccwuji save "fix the thing"', 0, id="save"),
    pytest.param("ccwuji status --actor me", 0, id="status-actor"),
    pytest.param("ccwuji log --actor me", 0, id="log-actor"),
])
def test_pretool_ccwuji_staff_verbs(tmp_path, session, agent_id, command, expected):
    token = "--actor" if command in ("ccwuji save --actor me", "ccwuji absorb --actor=me",
                                     "ccwuji resolve --actor me", "ccwuji --actor me save") else "codeteam-land"
    _assert_ccwuji_session(tmp_path, session, command, agent_id, expected, token)
