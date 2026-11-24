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
    pytest.param("cd {S}\nrm {R}/x", "O", "deny", id="newline-rm-harness"),
    pytest.param("echo ok\nrm {S}/x", "O", "allow", id="newline-rm-outside"),
    pytest.param("cd {R}\ngit commit -m x", "O", "deny", id="newline-cd-commit"),
    pytest.param("echo x>{R}/f", "O", "deny", id="redirect-glued-harness"),
    pytest.param("echo x>>{R}/f", "O", "deny", id="append-glued-harness"),
    pytest.param("echo x>{S}/f", "O", "allow", id="redirect-glued-outside"),
    pytest.param("cat <<EOF\nit's\nEOF\necho x>{R}/f", "O", "deny", id="heredoc-apostrophe-redirect"),
    pytest.param("env git archive -o {R}/x.tar HEAD", "O", "deny", id="env-archive-harness"),
    pytest.param("nohup git archive -o {R}/x.tar HEAD", "O", "deny", id="nohup-archive-harness"),
    pytest.param("timeout 60 git archive -o {R}/x.tar HEAD", "O", "deny", id="timeout-archive-harness"),
    pytest.param("nice -n 5 git -C {R} commit -m x", "O", "deny", id="nice-commit-harness"),
    pytest.param("env git archive -o {S}/x.tar HEAD", "O", "allow", id="env-archive-outside"),
    pytest.param("env -S 'git archive -o {R}/x.tar HEAD'", "O", "deny", id="env-split-archive"),
    pytest.param("sudo -s git archive -o {R}/x.tar HEAD", "O", "deny", id="sudo-shell-archive"),
    pytest.param("env -C {R} tar -xf t", "O", "deny", id="env-cd-tar"),
    pytest.param("env -C {R} touch f", "O", "deny", id="env-cd-touch"),
    pytest.param("cd {R} && tar -xf t >/dev/null", "O", "deny", id="tar-stdout-glued"),
    pytest.param("cd {R} && unzip -q a.zip >/dev/null", "O", "deny", id="unzip-stdout"),
    pytest.param("cd {R} && unzip -q a.zip 1>/dev/null", "O", "deny", id="unzip-stdout-fd"),
    pytest.param("cd {R} && unzip -q a.zip &>/dev/null", "O", "deny", id="unzip-stdout-stderr"),
    pytest.param("cd {R} && unzip -q a.zip >>/dev/null", "O", "deny", id="unzip-stdout-append"),
    pytest.param("cd {R} && unzip -q a.zip >|/dev/null", "O", "deny", id="unzip-stdout-clobber"),
    pytest.param("cd {R} && unzip -q a.zip >| /dev/null", "O", "deny", id="unzip-stdout-clobber-spaced"),
    pytest.param("cd {S} && unzip -q a.zip >/dev/null", "O", "allow", id="unzip-stdout-outside"),
    pytest.param("cd {R} && unzip -q a.zip 2>/dev/null", "O", "allow", id="unzip-stderr-harness"),
    pytest.param("tar -xf t -C {R}", "O", "deny", id="tar-dest-harness"),
    pytest.param("tar -x -f t -C {R}", "O", "deny", id="tar-split-flags-harness"),
    pytest.param("tar xf t -C {R}", "O", "deny", id="tar-old-flags-harness"),
    pytest.param("tar -xf t --directory={R}", "O", "deny", id="tar-directory-equals"),
    pytest.param("tar -xf t --directory {R}", "O", "deny", id="tar-directory-spaced"),
    pytest.param("cd {R} && tar -xf t", "O", "deny", id="tar-cwd-harness"),
    pytest.param("tar -xf t -C {S}", "O", "allow", id="tar-dest-outside"),
    pytest.param("cd {R} && tar -xf t -C {S}", "O", "allow", id="tar-cwd-harness-dest-outside"),
    pytest.param("cd {R} && tar -tf t", "O", "allow", id="tar-list-harness"),
    pytest.param("cd {R} && tar -xf t -O", "O", "allow", id="tar-stdout-harness"),
    pytest.param("GIT_DIR=../R/.git git commit -m x", "O", "deny", id="git-dir-relative-harness"),
    pytest.param("GIT_WORK_TREE=../R git commit -m x", "O", "deny", id="git-work-tree-relative-harness"),
    pytest.param("env GIT_DIR=../R/.git git commit -m x", "O", "deny", id="env-git-dir-harness"),
    pytest.param("X={R} git --config-env core.worktree=X commit -m x", "O", "deny", id="git-config-env-harness"),
    pytest.param("git --config-env=core.worktree=X commit -m x", "O", "deny", id="git-config-env-unassigned"),
    pytest.param("GIT_DIR={S}/repo/.git git -c core.worktree=../../../R commit -m x",
                 "O", "deny", id="git-dir-config-worktree-harness"),
    pytest.param("GIT_DIR=../S/repo/.git git commit -m x", "O", "allow", id="git-dir-relative-outside"),
    pytest.param("X={S} git --config-env core.worktree=X commit -m x", "O", "allow", id="git-config-env-outside"),
    pytest.param("noglob git archive -o {R}/x.tar HEAD", "O", "deny", id="noglob-archive-harness"),
    pytest.param("! git archive -o {R}/x.tar HEAD", "O", "deny", id="negated-archive-harness"),
    pytest.param("nocorrect tar -xf t -C {R}", "O", "deny", id="nocorrect-tar-harness"),
    pytest.param("env -S'git archive -o {R}/x.tar HEAD'", "O", "deny", id="env-split-glued"),
    pytest.param("env -C{R} tar -xf t", "O", "deny", id="env-cd-glued"),
    pytest.param('env -C "$NOPE_UNSET_VAR/x" tar -xf t', "O", "deny", id="env-cd-unknown"),
    pytest.param('env -C "$NOPE_UNSET_VAR/../..{R}" tar -xf t', "O", "deny", id="env-cd-unset-dotdot"),
    pytest.param('env -C "$HOME/x" tar -xf t', "O", "allow", id="env-cd-home-outside"),
    pytest.param("tar --extr -f t --dir={R}", "O", "deny", id="tar-long-prefix-harness"),
    pytest.param("tar --extract --file -O --directory {R}", "O", "deny", id="tar-file-option-looking-harness"),
    pytest.param("tar --extract --file -O --directory {S}", "R", "allow", id="tar-file-option-looking-outside"),
    pytest.param("tar --newer-ctime-than -O --extract --directory {R}",
                 "O", "deny", id="tar-ctime-file-option-looking-harness"),
    pytest.param("tar --extract --cd {R} -f t", "O", "deny", id="tar-cd-alias-harness"),
    pytest.param("export GIT_DIR={R}/.git && git commit -m x", "O", "deny", id="export-git-dir-harness"),
    pytest.param("export GIT_WORK_TREE=../R; git commit -m x", "O", "deny", id="export-git-work-tree-harness"),
    pytest.param("export GIT_DIR={S}/repo/.git && git commit -m x", "O", "allow", id="export-git-dir-outside"),
    pytest.param("export HOME={R} && env -C $HOME tar -xf t", "O", "deny", id="export-home-env-cd"),
    pytest.param("HOME={R}; env -C $HOME tar -xf t", "O", "deny", id="assign-home-env-cd"),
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


@pytest.mark.parametrize("tool,root,suffix,depth,expected,unreadable", [
    pytest.param("Edit", "R", "\0x", 0, "deny", True, id="edit-nul"),
    pytest.param("Bash", "R", "\0x", 0, "deny", True, id="redirect-nul"),
    pytest.param("Edit", "R", "", 0, "deny", False, id="edit-harness"),
    pytest.param("Bash", "R", "", 0, "deny", False, id="redirect-harness"),
    pytest.param("Edit", "S", "", 0, "allow", False, id="edit-outside"),
    pytest.param("Bash", "S", "", 0, "allow", False, id="redirect-outside"),
    pytest.param("Bash", "R", "", 400, "deny", True, id="nested-too-deep"),
])
def test_harness_unreadable_input(harness, tool, root, suffix, depth, expected, unreadable):
    paths, env = harness
    target = str(paths[root] / "file") + suffix
    tool_input = {"file_path": target} if tool == "Edit" else {
        "command": ("sudo -s " * depth + "touch " if depth else "echo x > ") + shlex.quote(target),
    }
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[3] / "share/claude-hooks/harness-guard.py")],
        input=json.dumps({"tool_name": tool, "tool_input": tool_input, "cwd": str(paths["O"])}),
        capture_output=True, text=True, env=env, timeout=30,
    )
    output = json.loads(result.stdout) if result.stdout.strip() else {}
    hook = output.get("hookSpecificOutput", {})
    assert hook.get("permissionDecision", "allow") == expected, result.stderr
    if unreadable:
        assert "cannot read the" in hook.get("permissionDecisionReason", "")
