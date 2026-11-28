"""Disk-space commands through the real zone guard hook."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _git(pins, cwd, *args):
    # Every GIT_* goes: GIT_CONFIG_GLOBAL, GIT_CONFIG_COUNT/KEY/VALUE or GIT_DIR from the outer run would bring the
    # user's signing, hooks or repository in. ~/.gitconfig and $XDG_CONFIG_HOME/git/config carry commit.gpgsign and
    # core.hooksPath, the system gitconfig can set the same, git init copies hooks from the template folder (an
    # empty one copies none), and a fixed identity keeps commits from depending on the OS user and host.
    env = {key: val for key, val in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update(HOME=str(pins / "home"), XDG_CONFIG_HOME=str(pins / "xdg"), GIT_CONFIG_NOSYSTEM="1",
               GIT_TEMPLATE_DIR=str(pins / "template"),
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    subprocess.run(["git", *args], cwd=cwd, check=True, timeout=30, capture_output=True, env=env)


@pytest.fixture(scope="module")
def lane_tree(tmp_path_factory):
    """A lane repo with packages/Widget/app/tracked and f added to git."""
    pins = tmp_path_factory.mktemp("pinned-git")
    for folder in ("home", "xdg", "template"):
        (pins / folder).mkdir()
    with tempfile.TemporaryDirectory(prefix="zone-guard-disk-", dir="/private/tmp") as temp:
        home = Path(temp).resolve()
        team = home / "devlop/team-x"
        repo = team / "workcrews/Widget/repo-Widget"
        inside = repo / "packages/Widget/app"
        inside.mkdir(parents=True)
        (team / "team").mkdir()
        (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
        manifest = team / "team.toml"
        manifest.write_text('product = "codeteam"\n\n[[lanes]]\nname = "Widget"\npath = "packages/Widget"\n')
        _git(pins, home, "init", "-q", str(repo))
        (inside / "tracked").touch()
        (repo / "f").touch()
        _git(pins, home, "-C", str(repo), "add", "packages", "f")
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
def test_integration_zone_guard_du_df(lane_tree, session, command, exit_code):
    tree = lane_tree
    (tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    env = {key: val for key, val in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(tree.home), "CODETEAM_HOME": str(tree.home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(tree.manifest),
                "CODETEAM_SESSION": "Widget" if session == "lane" else "Kong-X"})
    if session == "lane":
        env.update({"CODETEAM_ZONE": "packages/Widget", "CODETEAM_SWT": str(tree.repo)})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(tree.inside)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    assert result.returncode == exit_code
    if command == "rm ../../../f":
        assert str(tree.repo / "f") in result.stderr
    elif exit_code:
        assert result.stderr == "Zone guard: Disk space is the tools' job: they measure it correctly and clean up. Don't check it, and don't stop work for it.\n"
    else:
        assert result.stderr == ""
