import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest


@pytest.fixture(scope="module")
def harness_tree(tmp_path_factory):
    """(paths, env): the module's scratch folders and the hook's env. harness-guard.py writes nothing in them."""
    base = tmp_path_factory.mktemp("harness").resolve()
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


@pytest.fixture
def harness(harness_tree):
    """harness_tree without the R/x and S/x the glob cases touch, and a fresh copy of the env."""
    paths, env = harness_tree
    for name in ("R", "S"):
        (paths[name] / "x").unlink(missing_ok=True)
    return paths, dict(env)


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
    pytest.param("GIT_DIR=$CODETEAM_HOME/.git git commit -m x", "O", "deny", id="var-git-dir-harness"),
    pytest.param("export H={R} && export GIT_DIR=$H/.git && git commit -m x",
                 "O", "deny", id="var-export-git-dir-harness"),
    pytest.param("GIT_DIR=$NOPE_UNSET_VAR/.git git commit -m x", "O", "deny", id="var-git-dir-unknown"),
    pytest.param("git --git-dir=$CODETEAM_HOME/.git commit -m x", "O", "deny", id="var-git-option-dir"),
    pytest.param("git --work-tree $CODETEAM_HOME commit -m x", "O", "deny", id="var-git-option-work-tree"),
    pytest.param("git -C $CODETEAM_HOME commit -m x", "O", "deny", id="var-git-c-harness"),
    pytest.param('git -C "$NOPE_UNSET_VAR" commit -m x', "O", "deny", id="var-git-c-unknown"),
    pytest.param("git -c core.worktree=$CODETEAM_HOME commit -m x", "O", "deny", id="var-git-config-worktree"),
    pytest.param("cd $CODETEAM_HOME && touch f", "O", "deny", id="var-cd-harness"),
    pytest.param('cd "$NOPE_UNSET_VAR" && touch f', "O", "deny", id="var-cd-unknown"),
    pytest.param("cd ${{CODETEAM_HOME}} && git commit -m x", "O", "deny", id="var-braced-cd-git"),
    pytest.param("env -C `echo x` touch f", "O", "deny", id="backtick-env-cd"),
    pytest.param("sudo -D $CODETEAM_HOME touch f", "O", "deny", id="var-sudo-cd-harness"),
    pytest.param("GIT_DIR=$HOME/x/.git git commit -m x", "O", "allow", id="var-git-dir-outside"),
    pytest.param("git -C $HOME commit -m x", "O", "allow", id="var-git-c-outside"),
    pytest.param("cd $HOME && touch f", "O", "allow", id="var-cd-outside"),
    pytest.param('cd "$NOPE_UNSET_VAR" && ls', "O", "allow", id="var-cd-unknown-read"),
    pytest.param("GIT_DIR={S}/repo/.git git commit -m x", "O", "allow", id="git-dir-literal-outside"),
    pytest.param("command cd {R} && touch f", "O", "deny", id="command-cd-harness"),
    pytest.param("time cd {R} && touch f", "O", "deny", id="time-cd-harness"),
    pytest.param("sudo -e {R}/f", "O", "deny", id="sudo-edit-harness"),
    pytest.param("sudo -e {S}/f", "O", "allow", id="sudo-edit-outside"),
    pytest.param("X=/x$(true); touch $X/f", "O", "deny", id="unknown-assigned-touch"),
    pytest.param("touch $NOPE_UNSET_VAR/f", "O", "deny", id="unknown-variable-touch"),
    pytest.param("touch `pwd`/f", "O", "deny", id="unknown-backtick-touch"),
    pytest.param("tar -xf t -C $NOPE_UNSET_VAR", "O", "deny", id="unknown-variable-tar"),
    pytest.param("touch $HOME/f", "O", "allow", id="home-variable-touch"),
    pytest.param("echo $NOPE_UNSET_VAR", "O", "allow", id="unknown-variable-read"),
    pytest.param("noglob cd {R} && touch f", "O", "deny", id="noglob-cd-harness"),
    pytest.param("nocorrect cd {R} && touch f", "O", "deny", id="nocorrect-cd-harness"),
    pytest.param("builtin cd {R} && touch f", "O", "deny", id="builtin-cd-harness"),
    pytest.param("! cd {R}; touch f", "O", "deny", id="negated-cd-harness"),
    pytest.param("noglob cd {S} && touch f", "O", "allow", id="noglob-cd-outside"),
    pytest.param("GIT_WORK_TREE=$CODETEAM_HOME git commit -m x", "O", "deny", id="var-git-work-tree-harness"),
    pytest.param("CODETEAM_HOME={S} GIT_WORK_TREE=$CODETEAM_HOME git commit -m x",
                 "O", "deny", id="prefix-work-tree-outer-harness"),
    pytest.param("export H={R} && H={S} GIT_DIR=$H/.git git commit -m x",
                 "O", "deny", id="prefix-git-dir-outer-harness"),
    pytest.param("H={S} GIT_DIR={S}/repo/.git git commit -m x", "O", "allow", id="prefix-git-dir-literal-outside"),
    pytest.param("cd {{{R},{S}}}; touch f", "R", "deny", id="brace-cd-multiple-dirs"),
    pytest.param("cd {R} {S}; touch f", "R", "deny", id="cd-multiple-dirs"),
    pytest.param("touch {R}*/x", "O", "deny", id="glob-harness-folder"),
    pytest.param("touch {S}*/x", "O", "allow", id="glob-outside-folder"),
    pytest.param("touch {{{R}/x,{S}/y}}", "O", "deny", id="brace-touch-mixed"),
    pytest.param("touch {S}/{{a,b}}", "O", "allow", id="brace-touch-outside"),
    pytest.param("rm {R}/{{a,b}}", "O", "deny", id="brace-rm-harness"),
    pytest.param("cp f {{{S},{R}}}/", "O", "deny", id="brace-cp-mixed"),
    pytest.param("echo {{x,y}}", "O", "allow", id="brace-echo-read"),
])
def test_harness_archive_decision(harness, shell_expansion, command, cwd, expected):
    paths, env = harness
    if command in ("touch {R}*/x", "touch {S}*/x"):
        folder = paths["R" if command == "touch {R}*/x" else "S"]
        (folder / "x").touch()
        for shell in ("bash", "zsh"):
            assert shell_expansion(shell, f"{shlex.quote(str(folder))}*/x") == [str(folder / 'x')]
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


def test_unknown_write_refusal_names_edit(harness):
    paths, env = harness
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[3] / "share/claude-hooks/harness-guard.py")],
        input=json.dumps({
            "tool_name": "Bash",
            "tool_input": {"command": "rm $NOPE_UNSET_VAR/f"},
            "cwd": str(paths["O"]),
        }),
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
        check=True,
    )
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    assert "Edit" in output["permissionDecisionReason"]
