# codechi:test zit
from dan.paths.env_name import env_name
import pytest

from dan.hooks.session import Session
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


@pytest.mark.parametrize("marked,setup,folder,command,allowed", [
    pytest.param(True, "plain", "scratchpad", "git commit -m x", True, id="marked-commit"),
    pytest.param(True, "plain", "swt", "git --namespace=x -C {clone} commit -m m", True, id="namespace-glued"),
    pytest.param(True, "plain", "swt", "git --namespace x -C {clone} commit -m m", True, id="namespace-separate"),
    pytest.param(True, "plain", "swt", "git --attr-source=HEAD -C {clone} commit -m m", True, id="attr-source-glued"),
    pytest.param(True, "plain", "swt", "git --attr-source HEAD -C {clone} commit -m m", True, id="attr-source-separate"),
    pytest.param(True, "plain", "scratchpad", "env -S '' git commit -m x", False, id="env-empty-split-depth"),
    pytest.param(True, "plain", "scratchpad", "git push fork main", True, id="marked-push"),
    pytest.param(True, "plain", "swt", "git -C {clone} push fork main", True, id="marked-push-C"),
    pytest.param(True, "plain", "scratchpad",
                 "gh pr create --repo colbymchenry/codegraph --head codedaptive:feature --title t --body b",
                 True, id="gh-pr"),
    pytest.param(True, "plain", "scratchpad",
                 'gh pr create --repo colbymchenry/codegraph --head codedaptive:feature --title t --body "# Title\n\nIt doesn\'t work"',
                 True, id="gh-pr-body-hash-newlines"),
    pytest.param(True, "plain", "scratchpad",
                 'gh pr create --repo colbymchenry/codegraph --head codedaptive:feature --title t --body "# Title It doesn\'t work"',
                 True, id="gh-pr-body-hash-one-line"),
    pytest.param(True, "plain", "scratchpad",
                 'gh pr create --repo colbymchenry/codegraph --head codedaptive:feature --title t --body "Title\n\nIt doesn\'t work"',
                 True, id="gh-pr-body-newlines-no-hash"),
    pytest.param(False, "plain", "scratchpad", "git commit -m x", False, id="unmarked-commit"),
    pytest.param(False, "plain", "scratchpad", "git push fork main", False, id="unmarked-push"),
    pytest.param(True, "plain", "ledger", "git commit -m x", False, id="ledger-commit"),
    pytest.param(True, "plain", "ledger", "git push fork main", False, id="ledger-push"),
    pytest.param(True, "plain", "scratchpad", "git --work-tree={swt} commit -m x", False, id="other-worktree"),
    pytest.param(True, "plain", "scratchpad", "git push upstream main", False, id="upstream"),
    pytest.param(True, "plain", "scratchpad", "git push", False, id="bare-push"),
    pytest.param(True, "plain", "scratchpad", "git -c alias.ci=commit ci -m x", False, id="alias"),
    pytest.param(True, "plain", "swt", "cd {clone} && git commit -m x", True, id="cd-then-commit"),
    pytest.param(True, "plain", "scratchpad", "git add -A && git commit -m x", True, id="add-then-commit"),
    pytest.param(True, "plain", "scratchpad",
                 "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=x git add -A && git commit -m x",
                 "`GIT_CONFIG_KEY_0=core.fsmonitor`: the key makes git run a program", id="add-prefix-config"),
    pytest.param(True, "plain", "scratchpad", "git -c core.worktree={swt} commit -a -m x", False, id="c-worktree"),
    pytest.param(True, "config-worktree", "scratchpad", "git commit -m x", False, id="config-worktree"),
    pytest.param(True, "gitdir-file", "scratchpad", "git commit -m x", False, id="gitdir-file"),
    pytest.param(True, "gitdir-symlink", "scratchpad", "git commit -m x", False, id="gitdir-symlink"),
    pytest.param(True, "plain", "scratchpad", "git -c core.hooksPath=/tmp/h commit -m x", False, id="c-hookspath"),
    pytest.param(True, "plain", "scratchpad", "git -c core.pager=x commit -m x", False, id="c-core-pager"),
    pytest.param(True, "plain", "scratchpad", "git -c pager.commit=x commit -m x", False, id="c-pager-command"),
    pytest.param(True, "plain", "scratchpad", "git -c man.viewer=x commit -m x", False, id="c-man-viewer"),
    pytest.param(True, "plain", "scratchpad", "git -c help.browser=x push fork main", False, id="c-help-browser"),
    pytest.param(True, "local-sshcommand", "scratchpad", "git push fork main", False, id="local-sshcommand"),
    pytest.param(True, "plain", "scratchpad", "GIT_SSH_COMMAND=x git push fork main", False, id="env-ssh"),
    pytest.param(True, "pre-push-hook", "scratchpad", "git push fork main", False, id="pre-push-hook"),
    pytest.param(True, "plain", "scratchpad", "git config core.hooksPath /tmp/h && git commit -m x",
                 False, id="chain-config"),
    pytest.param(True, "plain", "scratchpad", "printf x > .git/hooks/pre-commit && git commit -m x",
                 False, id="chain-write"),
    pytest.param(True, "plain", "scratchpad", "eval 'git config core.hooksPath /tmp/h; git commit -m x'",
                 False, id="eval-chain"),
    pytest.param(True, "plain", "scratchpad", "sh -c 'git push fork main'", False, id="sh-c-push"),
    pytest.param(True, "plain", "scratchpad", "bash -c 'printf x > .git/hooks/pre-commit; git commit -m x'",
                 False, id="bash-c-chain"),
    pytest.param(True, "plain", "scratchpad", "PATH=/tmp/bin:/usr/bin git push fork main", False, id="path-prefix"),
    pytest.param(True, "plain", "scratchpad", "DYLD_INSERT_LIBRARIES=/tmp/x.dylib git push fork main",
                 False, id="dyld-prefix"),
    pytest.param(True, "plain", "scratchpad", "git --exec-path=/tmp/bin push fork main", False, id="exec-path"),
    pytest.param(True, "plain", "scratchpad", "git config --global core.hooksPath /tmp/h", False, id="global-config"),
    pytest.param(True, "junk-head", "scratchpad", "git commit -m x", False, id="junk-head"),
    pytest.param(True, "plain", "scratchpad", "GIT_AUTHOR_NAME=x git commit -m x", True, id="author-env"),
    pytest.param(True, "plain", "scratchpad", "git config --global --get user.name", True, id="global-read"),
])
def test_upstream_prs(tmp_path, marked, setup, folder, command, allowed):
    lane = tmp_path / "workcrews" / "upstream-prs"
    swt = lane / "repo"
    clone = lane / "scratchpad" / "pr"
    ledger = lane / "ledger" / "pr"
    cwd = {"swt": swt, "scratchpad": clone, "ledger": ledger}[folder]
    manifest = tmp_path / "team.toml"
    env = {env_name('CODETEAM_SESSION'): "upstream-prs", env_name('CODETEAM_ZONE'): "hooks",
           env_name('CODETEAM_SWT'): str(swt), env_name('CODETEAM_MANIFEST'): str(manifest)}
    ctx = Session(**hook_inputs(env, cwd=str(cwd)))
    files, git = ctx.ports.files, ctx.ports.git
    files.ensure_folder(swt)
    files.write_text(manifest, '[[lanes]]\nname = "upstream-prs"\n' + (
        'upstream_prs = { remote = "fork", url = "https://github.com/codedaptive/codegraph-hub.git" }\n'
        if marked else ""))
    for repo in (clone, ledger):
        files.ensure_folder(repo)
        git.init(str(repo))
        git.set_config(str(repo), "remote.fork.url", "https://github.com/codedaptive/codegraph-hub.git")
        git.set_config(str(repo), "remote.upstream.url", "https://github.com/colbymchenry/codegraph.git")
        if repo != clone or setup not in ("gitdir-file", "gitdir-symlink"):
            files.ensure_folder(repo / ".git/objects")
            files.ensure_folder(repo / ".git/refs")
            files.write_text(repo / ".git/HEAD", "ref: refs/heads/main\n")
    if setup in ("gitdir-file", "gitdir-symlink"):
        files.ensure_folder(swt / ".git/objects")
        files.ensure_folder(swt / ".git/refs")
        files.write_text(swt / ".git/HEAD", "ref: refs/heads/main\n")
        if setup == "gitdir-file":
            files.write_text(clone / ".git", f"gitdir: {swt}/.git\n")
        else:
            files.symlink(clone / ".git", swt / ".git")
    elif setup == "config-worktree":
        git.set_config(str(clone), "core.worktree", str(swt))
    elif setup == "local-sshcommand":
        git.set_config(str(clone), "core.sshCommand", "x")
    elif setup == "pre-push-hook":
        files.ensure_folder(clone / ".git/hooks")
        files.write_text(clone / ".git/hooks/pre-push", "#!/bin/sh\n", mode=0o755)
    elif setup == "junk-head":
        files.write_text(clone / ".git/HEAD", "junk\n")
    line = command.format(clone=clone, swt=swt)
    try:
        ctx.check_command(ctx, line, str(cwd))
        refusal = None
    except Denied as error:
        refusal = str(error)
    if allowed is True:
        assert refusal is None
    else:
        assert refusal is not None
        assert (allowed or "ruling R-1") in refusal
