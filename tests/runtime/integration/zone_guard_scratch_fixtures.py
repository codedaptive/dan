# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def scratch(tmp_path_factory):
    """The team tree and its git repo, built once for the module; `guard` puts back what a case changes."""
    base = tmp_path_factory.mktemp("ref-wrappers")
    home = base / "home"
    team = home / "devlop/team-example"
    repo = team / "workcrews/Widget/repo"
    inside = repo / "packages/Widget"
    inside.mkdir(parents=True)
    (inside / "tracked").touch()
    (repo / "outside").mkdir()
    (repo / "outside/tracked").touch()
    (repo / "f").touch()
    (repo / "script.sh").write_text("true\n")
    (team / "team").mkdir()
    lanes = team / "team/team.json"
    lanes.write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
    manifest = team / "team.toml"
    manifest.write_text('orchestrator_owns = ["outside"]\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), env_name('CODETEAM_HOME'): str(home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): "Widget",
                env_name('CODETEAM_ZONE'): "packages/Widget", env_name('CODETEAM_SWT'): str(repo)})
    (repo / ".git").mkdir()
    (repo / ".git/config").touch()
    return SimpleNamespace(home=home, team=team, repo=repo, inside=inside, manifest=manifest, env=env,
                           saved={lanes: lanes.read_bytes(), manifest: manifest.read_bytes()})


@pytest.fixture
def guard(scratch, run_hook):
    (scratch.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    for path, data in scratch.saved.items():
        path.write_bytes(data)
    home, team, repo, inside, manifest = scratch.home, scratch.team, scratch.repo, scratch.inside, scratch.manifest
    env = dict(scratch.env)

    def run(command, refused, token, unwalled=False, packages_only=False, walled=False):
        if unwalled or packages_only:
            env[env_name('CODETEAM_ZONE')] = "."
            (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
        if walled:
            env[env_name('CODETEAM_ZONE')] = "."
            (team / "team/team.json").write_text(json.dumps({"lanes": {
                "Widget": {"path": "."}, "Other": {"path": "packages/Other"}}}))
            (repo / "packages/Other").mkdir(exist_ok=True)
        if packages_only:
            manifest.write_text("")
        command = command.replace("{inside}", shlex.quote(str(inside))).replace(
            "{outside}", shlex.quote(str(repo / "outside")))
        if token:
            token = token.replace("{repo}", str(repo))
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
        log = home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert "Zone guard:" in result.stderr
            assert token in result.stderr
        else:
            assert result.stderr == ""
    return run


@pytest.fixture
def workshop_guard(docs_team, run_hook, tmp_path):
    def run(session, command, refused):
        home, team, repo, folder, sandbox, env = docs_team(tmp_path, session, "request", "", True)
        (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "."}}}))
        (folder / "docs/design/x.md").touch()
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(folder)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, cwd=folder)
        log = home / ".claude/audit/hook-events.log"
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert "docs/design/x.md" in result.stderr
        else:
            assert result.stderr == ""
    return run
