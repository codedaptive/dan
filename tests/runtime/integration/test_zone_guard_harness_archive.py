import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest


@pytest.fixture
def harness(tmp_path):
    base = tmp_path.resolve()
    paths = {name: base / name for name in ("R", "S", "W", "O", "home")}
    for path in paths.values():
        path.mkdir()
    git_dir = paths["S"] / "repo" / ".git"
    git_dir.mkdir(parents=True)
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n")
    (git_dir / "objects").mkdir()
    (git_dir / "refs").mkdir()
    paths["Q"] = paths["S"] / "repo" / "sub"
    paths["Q"].mkdir()
    paths["P"] = paths["S"] / "repo" / "fake"
    (paths["P"] / ".git").mkdir(parents=True)
    manifest = base / "moot.toml"
    manifest.write_text(f'product = "moot"\nworktree_root = "{paths["W"]}"\n')
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
    env.update(HOME=str(paths["home"]), CODETEAM_MANIFEST=str(manifest), CODETEAM_HOME=str(paths["R"]))
    return paths, env


@pytest.mark.parametrize("command,cwd,expected", [
    pytest.param(
        "cd {R} && git archive --format=tar --output={S}/tip.tar abc123 && "
        "git archive --format=tar --output={S}/land.tar landing && mkdir {S}/tip {S}/land && "
        "tar -xf {S}/tip.tar -C {S}/tip && tar -xf {S}/land.tar -C {S}/land && "
        "rm {S}/tip.tar {S}/land.tar && echo ok", "O", "allow", id="a-outside"),
    pytest.param(
        "cd {R} && git archive --format=tar --output={S}/tip.tar abc123 && "
        "git archive --format=tar --output={S}/land.tar landing && mkdir {S}/tip {S}/land && "
        "tar -xf {S}/tip.tar -C {S}/tip && tar -xf {S}/land.tar -C {S}/land && "
        "rm {S}/tip.tar {S}/land.tar && echo ok", "R", "allow", id="a-harness"),
    pytest.param(
        "mkdir -p {S}/tip && git -C {R} archive --format=tar abc123 > {S}/tip.tar && echo written",
        "O", "allow", id="b-outside"),
    pytest.param(
        "mkdir -p {S}/tip && git -C {R} archive --format=tar abc123 > {S}/tip.tar && echo written",
        "R", "allow", id="b-harness"),
    pytest.param(
        "mkdir -p {S}/tip {S}/land && git -C {W} archive --format=tar abc123 > {S}/tip.tar && echo tip-ok",
        "O", "allow", id="c-outside"),
    pytest.param(
        "mkdir -p {S}/tip {S}/land && git -C {W} archive --format=tar abc123 > {S}/tip.tar && echo tip-ok",
        "R", "allow", id="c-harness"),
    pytest.param("git -C {R} archive -o {R}/x.tar abc123", "O", "deny", id="output-short"),
    pytest.param("git -C {R} archive -o{R}/x.tar abc123", "O", "deny", id="output-short-glued"),
    pytest.param("git -C {R} archive --output={R}/x.tar abc123", "O", "deny", id="output-long"),
    pytest.param("cd {R} && git archive -o x.tar abc123", "O", "deny", id="output-relative"),
    pytest.param("git -C {R} archive abc123 > {R}/x.tar", "O", "deny", id="redirect-harness"),
    pytest.param("cd {R} && tar -xf t -C {R} > /dev/null", "O", "deny", id="tar-redirect-harness"),
    pytest.param("curl -o {R}/x https://example.invalid > /dev/null", "O", "deny", id="curl-redirect-harness"),
    pytest.param("cd {R} && tar -xf t > /dev/null", "O", "deny", id="tar-redirect-folder"),
    pytest.param("cd {R} && ls 2>/dev/null", "O", "allow", id="read-stderr-discarded"),
    pytest.param("rm {R}/teams/x.toml", "R", "deny", id="rm-harness-absolute"),
    pytest.param("cd {R} && ln -s {S}/tip", "O", "deny", id="ln-one-target-harness"),
    pytest.param("cd {R} && ln -s {S}/tip {S}/link", "O", "allow", id="ln-two-targets-outside"),
    pytest.param("git -c color.ui=false -C {R} commit -m x > {S}/out",
                 "O", "deny", id="global-opts-config-commit"),
    pytest.param("git -c core.worktree=../../R -C {S} checkout -- .",
                 "O", "deny", id="global-opts-config-worktree-checkout"),
    pytest.param("git -c core.worktree=../../../R checkout -- .",
                 "Q", "deny", id="global-opts-config-worktree-discovered"),
    pytest.param("git -c core.worktree=../../../R checkout -- .",
                 "P", "deny", id="global-opts-config-worktree-past-empty-git"),
    pytest.param("git -c k=v -C {R} archive -o x.tar HEAD",
                 "O", "deny", id="global-opts-config-archive-relative"),
    pytest.param("git -c k=v -C {R} archive -o {S}/x.tar HEAD",
                 "O", "allow", id="global-opts-config-archive-scratch"),
    pytest.param("git --no-pager --namespace n -C {R} commit -m x",
                 "O", "deny", id="global-opts-namespace-commit"),
    pytest.param("git --git-dir=../R/.git commit -m x",
                 "O", "deny", id="global-opts-git-dir-commit"),
    pytest.param("git --work-tree=../R commit -m x",
                 "O", "deny", id="global-opts-work-tree-commit"),
    pytest.param("/usr/bin/git -C {R} commit -m x",
                 "O", "deny", id="global-opts-absolute-git-commit"),
])
def test_harness_archive_decision(harness, command, cwd, expected):
    paths, env = harness
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[3] / "share/claude-hooks/harness-guard.py")],
        input=json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": command.format(**{key: shlex.quote(str(path)) for key, path in paths.items()})},
            "cwd": str(paths[cwd]),
        }),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=True,
    )
    output = json.loads(result.stdout) if result.stdout.strip() else {}
    decision = output.get("hookSpecificOutput", {}).get("permissionDecision", "allow")
    assert decision == expected
