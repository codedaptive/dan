# codechi:test rit
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def lane_tree(tmp_path_factory):
    home = tmp_path_factory.mktemp("disk")
    team = home / "devlop/team-x"
    repo = team / "workcrews/Widget/repo-Widget"
    inside = repo / "packages/Widget/app"
    inside.mkdir(parents=True)
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
    manifest = team / "team.toml"
    manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "packages/Widget"\n')
    (repo / ".git").mkdir()
    (inside / "tracked").touch()
    (repo / "f").touch()
    yield SimpleNamespace(home=home, repo=repo, inside=inside, manifest=manifest)


@pytest.mark.parametrize("session,command,exit_code", [
    pytest.param("lane", "du -sh .", 2, id="lane-du"),
    pytest.param("lane", "df -h", 2, id="lane-df"),
    pytest.param("kong", "du -sh .", 2, id="kong-du"),
    pytest.param("kong", "df -h", 2, id="kong-df"),
    pytest.param("lane", "sudo du -sh .", 2, id="lane-sudo-du"),
    pytest.param("kong", "env df -h", 2, id="kong-env-df"),
    pytest.param("lane", "nice du .", 2, id="lane-nice-du"),
    pytest.param("kong", "/usr/bin/du -sh .", 2, id="kong-absolute-du"),
    pytest.param("lane", "bash -c 'df -h'", 2, id="lane-bash-df"),
    pytest.param("lane", "timeout 5 du .", 2, id="lane-timeout-du"),
    pytest.param("lane", "nohup df -h", 2, id="lane-nohup-df"),
    pytest.param("lane", "command du .", 2, id="lane-command-du"),
    pytest.param("lane", "time df -h", 2, id="lane-time-df"),
    pytest.param("lane", "doas du .", 2, id="lane-doas-du"),
    pytest.param("lane", "flock f df -h", 2, id="lane-flock-df"),
    pytest.param("lane", "setsid du .", 2, id="lane-setsid-du"),
    pytest.param("lane", "su -c 'df -h'", 2, id="lane-su-df"),
    pytest.param("lane", "sh -c 'du .'", 2, id="lane-sh-du"),
    pytest.param("lane", "zsh -c 'df -h'", 2, id="lane-zsh-df"),
    pytest.param("lane", "dash -c 'du .'", 2, id="lane-dash-du"),
    pytest.param("lane", "fish -c 'df -h'", 2, id="lane-fish-df"),
    pytest.param("lane", "stdbuf -o0 du .", 2, id="lane-stdbuf-du"),
    pytest.param("lane", "builtin df -h", 2, id="lane-builtin-df"),
    pytest.param("lane", "dust", 0, id="lane-dust"),
    pytest.param("lane", "dfx", 0, id="lane-dfx"),
    pytest.param("kong", "dust", 0, id="kong-dust"),
    pytest.param("kong", "dfx", 0, id="kong-dfx"),
    pytest.param("lane", "caffeinate -t 60 du -sh .", 2, id="a1-caffeinate-t-du"),
    pytest.param("lane", "caffeinate -w 1 du .", 2, id="a1-caffeinate-w-du"),
    pytest.param("lane", "exec -a x du .", 2, id="a1-exec-a-du"),
    pytest.param("lane", "watch du -sh .", 2, id="a1-watch-du"),
    pytest.param("lane", "watch -n 5 du .", 2, id="a1-watch-n-du"),
    pytest.param("lane", "ionice -c 3 du .", 2, id="a1-ionice-c-du"),
    pytest.param("lane", "ionice -n 7 du .", 2, id="a1-ionice-n-du"),
    pytest.param("lane", "taskset 1 du .", 2, id="a1-taskset-du"),
    pytest.param("lane", "taskset -c 0 du .", 2, id="a1-taskset-c-du"),
    pytest.param("lane", "xargs du", 2, id="a1-xargs-du"),
    pytest.param("lane", r"find . -exec du {} +", 2, id="a1-find-du"),
    pytest.param("lane", "caffeinate -t 60 ls", 0, id="a1-allow-caffeinate-ls"),
    pytest.param("lane", "rm ../../../f", 2, id="outside-control"),
])
def test_integration_zone_guard_du_df(lane_tree, run_hook, session, command, exit_code):
    tree = lane_tree
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    env = {key: val for key, val in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(tree.home), env_name('CODETEAM_HOME'): str(tree.home / "devlop/codeteam"),
                env_name('CODETEAM_MANIFEST'): str(tree.manifest),
                env_name('CODETEAM_SESSION'): "Widget" if session == "lane" else "Kong-X"})
    if session == "lane":
        env.update({env_name('CODETEAM_ZONE'): "packages/Widget", env_name('CODETEAM_SWT'): str(tree.repo)})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(tree.inside)}
    result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env)
    assert result.returncode == exit_code
    if command == "rm ../../../f":
        assert str(tree.repo / "f") in result.stderr
    elif exit_code == 2:
        assert "Disk space" in result.stderr
    else:
        assert result.stderr == ""
