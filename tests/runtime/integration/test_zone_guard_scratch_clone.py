"""R-1 checks for a lane's scratchpad clone through the pretool hook."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _env(home, repo):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update({"HOME": str(home), "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_BIN": "/usr/bin/false", "CODETEAM_SESSION": "Widget",
                "CODETEAM_ZONE": "packages/Widget", "CODETEAM_SWT": str(repo),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
                "GIT_CEILING_DIRECTORIES": str(home)})
    return env


@pytest.fixture(scope="module")
def scratch_tree(tmp_path_factory):
    """The lane's repo, committed, and its two scratchpad clones; the cases only judge commands against them."""
    home = tmp_path_factory.mktemp("scratch-clone") / "home"
    team = home / "devlop/team-example"
    lane = team / "workcrews/Widget"
    repo = lane / "repo"
    clone = lane / "scratchpad/clone"
    clone2 = clone.parent / "second"
    (repo / "packages/Widget").mkdir(parents=True)
    (team / "team").mkdir()
    (team / "team/team.json").write_text(json.dumps({"lanes": {"Widget": {"path": "packages/Widget"}}}))
    (repo / "tracked").write_text("initial\n")
    env = _env(home, repo)
    for args in (["init", "-q", str(repo)],
                 ["-C", str(repo), "add", "tracked"],
                 ["-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
                 ["clone", "-q", str(repo), str(clone)],
                 ["-C", str(clone), "config", "alias.ci", "commit"],
                 ["clone", "-q", str(repo), str(clone2)],
                 ["-C", str(clone2), "config", "alias.ci", "commit"]):
        subprocess.run(["git", *args], env=env, check=True, capture_output=True)
    return SimpleNamespace(home=home, lane=lane, repo=repo, clone=clone, clone2=clone2)


@pytest.fixture
def tree(scratch_tree):
    """The module's tree with the hook's audit log, the one file pretool writes, removed."""
    (scratch_tree.home / ".claude/audit/hook-events.log").unlink(missing_ok=True)
    return scratch_tree


@pytest.mark.parametrize("command,exit_code", [
    pytest.param(
        "git -C {glob} commit -m x", 2,
        id="glob-c-commit",
    ),
    pytest.param(
        "git --git-dir={glob}/.git commit -m x", 2,
        id="glob-git-dir-commit",
    ),
    pytest.param(
        "git --git-dir={{/x,{clone}/.git}}{{,}} commit -m x", 2,
        id="brace-git-dir-commit",
    ),
    pytest.param(
        "git --git-dir={{/x,{clone}/.git}}{{,}}{{,}}{{,}}{{,}}{{,}}{{,}}{{,}}{{,}}{{,}} commit -m x", 2,
        id="brace-over-limit-git-dir-commit",
    ),
    pytest.param(
        "git --git-dir={{/x,{clone}/.git}}{{,}} ci -m x", 2,
        id="brace-git-dir-alias",
    ),
    pytest.param(
        "git --git-dir={glob}/.git ci -m x", 2,
        id="glob-git-dir-alias",
    ),
    pytest.param(
        "git --git-dir={clone}/.git status", 0,
        id="plain-git-dir-status",
    ),
    pytest.param(
        "git --git-dir={glob}/.git status", 0,
        id="glob-git-dir-status",
    ),
    pytest.param(
        "git --git-dir={clone}/.git ci -m x", 2,
        id="git-dir-clone-config-alias",
    ),
    pytest.param(
        "git -C {clone} -c alias.p='--no-pager push' p", 2,
        id="alias-global-option-push",
    ),
    pytest.param(
        "git -C {clone} -c alias.c='-c user.name=x commit' c -m x", 2,
        id="alias-config-option-commit",
    ),
    pytest.param(
        "git -C {clone} commit -m x", 2,
        id="direct-clone-commit",
    ),
    pytest.param(
        "git -C {glob} status", 0,
        id="glob-status",
    ),
    pytest.param(
        "git -C {clone} -c alias.s='--no-pager status' s", 0,
        id="alias-global-option-status",
    ),
    pytest.param(
        "git -C {missing} commit -m x", 2,
        id="unmatched-glob-commit",
    ),
    pytest.param(
        "git -C {lane_glob} commit -m x", 2,
        id="glob-scratchpad-folder-commit",
    ),
    pytest.param("cd {glob} && git ci -m x", 2,
                 id="cd-glob-alias"),
    pytest.param("env -C {glob} git ci -m x", 2,
                 id="env-c-glob-alias"),
    pytest.param("noglob cd {glob} && git ci -m x", 0,
                 id="noglob-cd-glob-alias"),
    pytest.param("noglob env -C {glob} git ci -m x", 0,
                 id="noglob-env-c-glob-alias"),
    pytest.param("cd {lane_glob} && git commit -m x", 2,
                 id="cd-glob-scratchpad-folder-commit"),
    pytest.param("GIT_COMMON_DIR={clone}/.git git ci -m x", 2,
                 id="common-dir-alias"),
    pytest.param("GIT_COMMON_DIR={clone}/.git git commit -m x", 2,
                 id="common-dir-commit"),
    pytest.param("GIT_OBJECT_DIRECTORY={clone}/.git/objects git commit -m x", 2,
                 id="object-dir-commit"),
    pytest.param("GIT_INDEX_FILE={clone}/.git/index git commit -m x", 2,
                 id="index-file-commit"),
    pytest.param("cd {glob} && git status", 0,
                 id="cd-glob-status"),
    pytest.param("GIT_DIR={clone}/.git git status", 0,
                 id="plain-git-dir-env-status"),
    pytest.param("cd {missing} ; git commit -m x", 0,
                 id="cd-missing-commit"),
    pytest.param("GIT_DIR={clone}/.git env -C {repo} git commit -m x", 2,
                 id="git-dir-before-env-c-commit"),
    pytest.param("cd {clone} && cd {{{clone},{clone2}}} && git ci -m x", 2, id="cd-brace-several"),
    pytest.param("env -C {{{clone},/usr/bin/env}} git ci -m x", 2, id="env-c-brace-several"),
    pytest.param("pushd {glob} && git ci -m x", 2, id="pushd-glob-alias"),
    pytest.param("sudo -D {glob} git ci -m x", 2, id="sudo-d-glob-alias"),
    pytest.param("env -C {glob} -S 'git ci -m x'", 2, id="env-c-glob-split-alias"),
    pytest.param("GIT_COMMON_DIR={clone}/.git sh -c 'git ci -m x'", 2, id="common-dir-sh-c"),
    pytest.param("GIT_COMMON_DIR={clone}/.git xargs git ci -m x", 2, id="common-dir-xargs"),
    pytest.param("cd {glob} && cd {repo} && git status", 0, id="cd-glob-back-status"),
])
def test_zone_guard_scratch_clone(tree, command, exit_code):
    clone, lane, repo = tree.clone, tree.lane, tree.repo
    command = command.format(clone=shlex.quote(str(clone)), clone2=shlex.quote(str(tree.clone2)), repo=shlex.quote(str(repo)),
                             glob=shlex.quote(str(clone.parent)) + "/cl*",
                             missing=shlex.quote(str(clone.parent)) + "/missing*",
                             lane_glob=shlex.quote(str(lane)) + "/scratchp?d/clone")
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=_env(tree.home, repo), check=False)
    log = tree.home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == exit_code, result.stderr
    if exit_code == 2:
        assert "ruling R-1" in result.stderr
