# Both command tables and their shared hook setup stay together to cover the ref-move contract.
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The request tree and its git repo, built once for the module; the sessions differ only in env."""
    home = tmp_path_factory.mktemp("ref-moves") / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    (team / "team.toml").write_text("")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_MANIFEST": str(team / "team.toml")})
    (request / "packages").mkdir()
    (request / "packages/fixture").write_text("fixture\n")
    subprocess.run(["git", "init", "-q", str(request)], env=env, capture_output=True, check=True)
    subprocess.run(["git", "-C", str(request), "add", "packages"], env=env, capture_output=True, check=True)
    return SimpleNamespace(home=home, team=team, request=request, env=env)


@pytest.fixture
def check_pretool(built):
    # The hook writes only its audit log: remove it so each case reads its own.
    log = built.home / ".claude/audit/hook-events.log"
    log.unlink(missing_ok=True)

    def check(session, command, refused, token, git):
        env = dict(built.env, CODETEAM_SESSION=session)
        if session == "lane":
            env.update({"CODETEAM_SWT": str(built.team / "workcrews/zone/swt"),
                        "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                        "CODETEAM_HOME": str(built.home / "devlop/codeteam")})
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(built.request)}
        result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                                text=True, capture_output=True, env=env, check=False)
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert result.stderr.startswith("Zone guard:")
            assert token in result.stderr
            if git:
                assert "outside zone" not in result.stderr
        else:
            assert result.stderr == ""
    return check


@pytest.mark.parametrize("session,command,refused,token", [
    pytest.param("lane", "git update-ref refs/heads/zone/x HEAD~1", True, "refs/heads/zone/x", id="update-ref-full"),
    pytest.param("lane", "git update-ref zone/x HEAD", True, "zone/x", id="update-ref-short"),
    pytest.param("lane", "git update-ref heads/zone/x HEAD", True, "heads/zone/x", id="update-ref-heads"),
    pytest.param("lane", "git update-ref -d refs/heads/zone/x", True, "refs/heads/zone/x", id="update-ref-delete"),
    pytest.param("lane", "git update-ref -m why refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="update-ref-message"),
    pytest.param("lane", "git update-ref --no-deref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="update-ref-no-deref"),
    pytest.param("lane", "git update-ref --stdin", True, "--stdin", id="update-ref-stdin"),
    pytest.param("lane", "git update-ref refs/heads/Zone/X HEAD", True, "refs/heads/Zone/X", id="update-ref-case"),
    pytest.param("lane", "git branch -f zone/x HEAD~1", True, "zone/x", id="branch-force-short"),
    pytest.param("lane", "git branch --force zone/x HEAD~1", True, "zone/x", id="branch-force-long"),
    pytest.param("lane", "git branch --forc zone/x HEAD~1", True, "zone/x", id="branch-force-abbrev"),
    pytest.param("lane", "git branch -fq zone/x HEAD~1", True, "zone/x", id="branch-force-bundled"),
    pytest.param("lane", "git branch zone/x -f HEAD~1", True, "zone/x", id="branch-force-after-name"),
    pytest.param("lane", "git branch -D zone/x", True, "zone/x", id="branch-delete-force"),
    pytest.param("lane", "git branch -d zone/x", True, "zone/x", id="branch-delete-short"),
    pytest.param("lane", "git branch --delete zone/x", True, "zone/x", id="branch-delete-long"),
    pytest.param("lane", "git branch -M mine zone/x", True, "zone/x", id="branch-move-force-destination"),
    pytest.param("lane", "git branch -m zone/x other", True, "zone/x", id="branch-move-source"),
    pytest.param("lane", "git branch --move zone/x other", True, "zone/x", id="branch-move-long"),
    pytest.param("lane", "git branch -C mine zone/x", True, "zone/x", id="branch-copy-force"),
    pytest.param("lane", "git branch --copy mine zone/x", True, "zone/x", id="branch-copy-long"),
    pytest.param("lane", "git symbolic-ref HEAD refs/heads/zone/x", True, "refs/heads/zone/x", id="symbolic-ref-destination"),
    pytest.param("lane", "git symbolic-ref refs/heads/zone/x refs/heads/mine", True, "refs/heads/zone/x", id="symbolic-ref-source"),
    pytest.param("lane", "git checkout -B zone/x", True, "zone/x", id="checkout-force-create"),
    pytest.param("lane", "git switch -C zone/x", True, "zone/x", id="switch-force-create-short"),
    pytest.param("lane", "git switch --force-create zone/x", True, "zone/x", id="switch-force-create-long"),
    pytest.param("lane", "git worktree add -B zone/x ../p", True, "zone/x", id="worktree-force-create"),
    pytest.param("lane", "git push . HEAD:zone/x", True, "zone/x", id="push-local-destination"),
    pytest.param("lane", "git push origin +HEAD:refs/heads/zone/x", True, "refs/heads/zone/x", id="push-force-destination"),
    pytest.param("lane", "git push origin zone/x", True, "zone/x", id="push-same-name"),
    pytest.param("lane", "git push --delete origin zone/x", True, "zone/x", id="push-delete-long"),
    pytest.param("lane", "git push -d origin zone/x", True, "zone/x", id="push-delete-short"),
    pytest.param("lane", "git fetch . +mine:refs/heads/zone/x", True, "refs/heads/zone/x", id="fetch-force-destination"),
    pytest.param("lane", "git fetch . --stdin", True, "--stdin", id="fetch-stdin"),
    pytest.param("lane", "git fetch origin '+refs/heads/*:refs/heads/*'", True, "refs/heads/*", id="fetch-glob-heads"),
    pytest.param("lane", "git fetch origin 'refs/*:refs/*'", True, "refs/*", id="fetch-glob-all"),
    pytest.param("lane", "git push origin 'refs/heads/*:refs/heads/*'", True, "refs/heads/*", id="push-glob"),
    pytest.param("lane", "git config alias.zz 'update-ref refs/heads/zone/x HEAD'", True, "refs/heads/zone/x", id="config-alias-set"),
    pytest.param("lane", 'git config alias.zz "update-ref \'refs/heads/zone/x"', True, "", id="malformed-alias-config-set"),
    pytest.param("lane", 'git -c alias.zz="update-ref \'refs/heads/zone/x" zz', True, "", id="malformed-alias-expansion"),
    pytest.param("lane", "git config --global alias.zz 'branch -D zone/x'", True, "zone/x", id="config-alias-global"),
    pytest.param("lane", "git config set alias.zz 'update-ref refs/heads/zone/x HEAD'", True, "refs/heads/zone/x", id="config-set-alias"),
    pytest.param("lane", "git config alias.zz '!git update-ref refs/heads/zone/x HEAD'", True, "refs/heads/zone/x", id="config-alias-shell"),
    pytest.param("lane", 'git config alias.zz \'!git update-ref refs/heads/"zone"/x HEAD\'', True, "refs/heads/zone/x", id="b1-shell-quoted-ref"),
    pytest.param("lane", r"git config alias.zz '!git update-ref refs/heads/zo\ne/x HEAD'", True, "refs/heads/zone/x", id="b1-shell-escaped-ref"),
    pytest.param("lane", "git config alias.zz '!git branch -D $Z'", True, "$Z", id="b2-shell-variable-ref"),
    pytest.param("lane", 'git -c \'alias.zz=!git update-ref "$1" "$2"\' zz refs/heads/zone/x HEAD', True, "refs/heads/zone/x", id="b2-shell-call-args"),
    pytest.param("lane", "git config alias.zz '!echo $HOME'", False, None, id="b2-allow-shell-echo-variable"),
    pytest.param("lane", "rm ../../../f", True, "team-example/f", id="b2-outside-control"),
    pytest.param("lane", "git config alias.zz update-ref && git zz refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="b3-same-line-update-ref"),
    pytest.param("lane", "git config alias.zz '!git branch -D' ; git zz zone/x", True, "zone/x", id="b3-same-line-shell-branch"),
    pytest.param("lane", "git config alias.zz status && git zz", False, None, id="b3-allow-same-line-status"),
    pytest.param("lane", "f() { git zz refs/heads/zone/x HEAD; }; git config alias.zz update-ref; f", True, "refs/heads/zone/x", id="rb2-function-before-config"),
    pytest.param("lane", "for i in 1 2; do git zz refs/heads/zone/x HEAD; git config alias.zz update-ref; done", True, "refs/heads/zone/x", id="rb2-loop-before-config"),
    pytest.param("lane", "git zz; git config alias.zz status", False, None, id="rb2-allow-status-after-use"),
    pytest.param("lane", "git -c 'alias.a=-c alias.b=update-ref b' a refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="b4-alias-expansion-config"),
    pytest.param("lane", "git config alias.zz '!cat f | xargs git branch -D'", True, "$XARGS_INPUT", id="b2-shell-judged-line"),
    pytest.param("lane", "git -c 'alias.a=-c include.path={alias_config} zz' a", True, "refs/heads/zone/x", id="b4-alias-expansion-include"),
    pytest.param("lane", "KONG_ALIAS='branch -f zone/x HEAD' git --config-env=alias.zz=KONG_ALIAS zz", True, "zone/x", id="b5-config-env-zone"),
    pytest.param("lane", "KONG_ALIAS=status git --config-env=alias.zz=KONG_ALIAS zz", False, None, id="b5-allow-config-env-status"),
    pytest.param("lane", "git --config-env alias.zz=NOPE zz", True, "NOPE", id="b5-config-env-unknown"),
    pytest.param("lane", "git config alias.zz '!echo zone-free'", False, None, id="allow-config-alias-shell-free"),
    pytest.param("lane", "git config alias.zz '!ls zone/docs'", False, None, id="allow-config-alias-shell-read"),
    pytest.param("lane", "git -c 'alias.zz=!ls zone/docs' zz", False, None, id="allow-shell-alias-read"),
    pytest.param("lane", "git config alias.zz '!echo hi && git branch -D zone/x'", True, "zone/x", id="config-alias-shell-chain"),
    pytest.param("lane", 'git config alias.zz "!sh -c \'git branch -D zone/x\'"', True, 'zone/x', id='config-alias-shell-sh-c'),
    pytest.param("lane", 'git config alias.zz \'!bash -c "git branch -D zone/x"\'', True, 'zone/x', id='config-alias-shell-bash-c'),
    pytest.param("lane", 'git config alias.zz \'!eval "git branch -D zone/x"\'', True, 'zone/x', id='config-alias-shell-eval'),
    pytest.param("lane", "git config alias.zz '!$(echo git) branch -D zone/x'", True, 'zone/x', id='config-alias-shell-substitution'),
    pytest.param("lane", "git config alias.zz '!G=git; $G branch -D zone/x'", True, 'zone/x', id='config-alias-shell-variable-set'),
    pytest.param("lane", "git config alias.zz '!$G branch -D zone/x'", True, 'zone/x', id='config-alias-shell-variable-command'),
    pytest.param("lane", 'git -c "$K=branch -f zone/x HEAD" zz', True, '$K=branch -f zone/x HEAD', id='config-key-variable'),
    pytest.param("lane", 'git config alias.zz \'!"gi"t branch -D zone/x\'', True, 'zone/x', id='config-alias-shell-quoted-git'),
    pytest.param("lane", "git config alias.zz '!g\\it branch -D zone/x'", True, 'zone/x', id='config-alias-shell-escaped-git'),
    pytest.param("lane", "git -c user.name='$X' lg", False, None, id="allow-config-dollar-other-key"),
    pytest.param("lane", "git -c include.path=$F lg", True, "include.path=$F", id="config-include-variable"),
    pytest.param("lane", "git -C /tmp update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="global-C"),
    pytest.param("lane", "git -c user.name=a branch -f zone/x HEAD", True, "zone/x", id="global-config"),
    pytest.param("lane", "git --git-dir=/tmp/g update-ref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="global-git-dir"),
    pytest.param("lane", "git --no-pager branch -D zone/x", True, "zone/x", id="global-no-pager"),
    pytest.param("lane", "git -c alias.ur=update-ref ur refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="global-alias"),
    pytest.param("lane", "git -c 'alias.zz=!git update-ref refs/heads/zone/x HEAD' zz", True, "refs/heads/zone/x", id="global-shell-alias"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0='update-ref refs/heads/zone/x HEAD' git zz", True, "refs/heads/zone/x", id="env-config-count"),
    pytest.param("lane", "GIT_CONFIG_PARAMETERS=\"'alias.zz=update-ref refs/heads/zone/x HEAD'\" git zz", True, "refs/heads/zone/x", id="env-config-parameters"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL={alias_config} git zz", True, "refs/heads/zone/x", id="env-config-global"),
    pytest.param("lane", "HOME={alias_home} git zz", True, "refs/heads/zone/x", id="env-home"),
    pytest.param("lane", "GIT_COMMON_DIR=$x git zz", True, "GIT_COMMON_DIR", id="env-common-dir-variable"),
    pytest.param("lane", "HOME=~/x git zz", True, "HOME", id="env-home-tilde"),
    pytest.param("lane", "GIT_COMMON_DIR={common_dir} git zz", False, None, id="allow-env-common-dir-literal"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0=status git zz", False, None, id="allow-env-config-other"),
    pytest.param("lane", "git -c alias.a1=a2 -c alias.a2=a3 -c alias.a3=a4 -c alias.a4=a5 -c alias.a5=a6 -c 'alias.a6=update-ref refs/heads/zone/x HEAD' a1", True, "refs/heads/zone/x", id="alias-chain-six"),
    pytest.param("lane", "git --git-dir={bare_repo} zz refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="alias-from-git-dir"),
    pytest.param("lane", 'git update-ref "$R" HEAD', True, "$R", id="update-ref-variable"),
    pytest.param("lane", "git $CMD refs/heads/zone/x HEAD", True, "$CMD", id="subcommand-variable"),
    pytest.param("lane", "git `echo update-ref` refs/heads/zone/x HEAD", True, "`echo", id="subcommand-backtick"),
    pytest.param("lane", "git ${CMD} refs/heads/zone/x HEAD", True, "${CMD}", id="subcommand-brace-variable"),
    pytest.param("lane", "git branch -D {zone/x,main}", True, "{zone/x,main}", id="rb1-ref-brace-alternatives"),
    pytest.param("lane", "git branch -D {z,}one/x", True, "{z,}one/x", id="rb1-ref-brace-middle"),
    pytest.param("lane", "git push origin HEAD@{1}:refs/heads/mine", False, None, id="rb1-allow-reflog-brace"),
    pytest.param("lane", "git {branch,status} -D zone/x", True, "{branch,status}", id="rb1-subcommand-brace"),
    pytest.param("lane", "git br* -D zone/x", True, "br*", id="rb1-subcommand-star"),
    pytest.param("lane", "git br?nch -D zone/x", True, "br?nch", id="rb1-subcommand-question"),
    pytest.param("lane", "git br[a]nch -D zone/x", True, "br[a]nch", id="rb1-subcommand-bracket"),
    pytest.param("lane", "git =branch -D zone/x", True, "=branch", id="rb1-subcommand-equals"),
    pytest.param("lane", "git -c 'alias.zz={branch,status}' zz -D zone/x", True, "{branch,status}", id="rb1-alias-word-brace"),
    pytest.param("lane", "git -c 'alias.zz=br*' zz -D zone/x", True, "br*", id="rb1-alias-word-star"),
    pytest.param("lane", "git -c 'alias.zz=br?nch' zz -D zone/x", True, "br?nch", id="rb1-alias-word-question"),
    pytest.param("lane", "git -c 'alias.zz=br[a]nch' zz -D zone/x", True, "br[a]nch", id="rb1-alias-word-bracket"),
    pytest.param("lane", "git -c 'alias.zz==branch' zz -D zone/x", True, "=branch", id="rb1-alias-word-equals"),
    pytest.param("lane", "git config alias.zz '!git branch -D {z,}one/x'", True, "{z,}one/x", id="rb1-shell-ref-brace"),
    pytest.param("lane", "git config alias.zz '!/usr/bin/gi[t] update-ref refs/heads/zone/x HEAD'", True, "refs/heads/zone/x", id="rb1-shell-command-bracket"),
    pytest.param("lane", "git status", False, None, id="allow-status"),
    pytest.param("lane", "git branch -D '~/zone'", True, "~/zone", id="branch-delete-tilde"),
    pytest.param("lane", "git update-ref refs/heads/mine HEAD~1", False, None, id="allow-update-ref-tilde-value"),
    pytest.param("lane", "git update-ref refs/heads/mine HEAD", False, None, id="allow-update-ref-other"),
    pytest.param("lane", "git update-ref refs/heads/mine zone/x", False, None, id="allow-update-ref-zone-value"),
    pytest.param("lane", "git branch -f mine HEAD", False, None, id="allow-branch-force-other"),
    pytest.param("lane", "git branch -f mine zone/x", False, None, id="allow-branch-zone-start-point"),
    pytest.param("lane", "git branch -D mine", False, None, id="allow-branch-delete-other"),
    pytest.param("lane", "git branch --list 'zone/*'", False, None, id="allow-branch-list"),
    pytest.param("lane", "git symbolic-ref HEAD", False, None, id="allow-symbolic-ref-read"),
    pytest.param("lane", "git symbolic-ref HEAD refs/heads/mine", False, None, id="allow-symbolic-ref-other"),
    pytest.param("lane", "git checkout -B mine zone/x", False, None, id="allow-checkout-zone-start-point"),
    pytest.param("lane", "git push origin HEAD:mine", False, None, id="allow-push-other"),
    pytest.param("lane", "git fetch origin zone/x", False, None, id="allow-fetch-zone-source"),
    pytest.param("lane", "git fetch origin 'refs/heads/*:refs/remotes/origin/*'", False, None, id="allow-fetch-glob-remotes"),
    pytest.param("lane", "git config alias.st status", False, None, id="allow-config-alias-other"),
    pytest.param("lane", "git config alias.zz 'branch -f mine HEAD'", False, None, id="allow-config-alias-mine"),
    pytest.param("lane", "git log zone/x", False, None, id="allow-log"),
    pytest.param("lane", "git branch -f zone-x HEAD", False, None, id="allow-zone-dash"),
    pytest.param("lane", "git update-ref refs/heads/notzone/x HEAD", False, None, id="allow-notzone"),
    pytest.param("orc", "git update-ref refs/heads/zone/x HEAD~1", False, None, id="orc-update-ref"),
    pytest.param("orc", "git branch -f zone/x HEAD~1", False, None, id="orc-branch-force"),
])
def test_git_ref_moves(tmp_path, check_pretool, session, command, refused, token):
    if "{alias_config}" in command or "{alias_home}" in command:
        alias_home = tmp_path / "alias-home"
        alias_home.mkdir()
        alias_config = alias_home / ".gitconfig"
        alias_config.write_text("[alias]\n    zz = update-ref refs/heads/zone/x HEAD\n")
        command = command.replace("{alias_config}", shlex.quote(str(alias_config)))
        command = command.replace("{alias_home}", shlex.quote(str(alias_home)))
    if "{common_dir}" in command:
        common_dir = tmp_path / "common"
        common_dir.mkdir()
        (common_dir / "config").write_text("[core]\n    repositoryformatversion = 0\n")
        command = command.replace("{common_dir}", shlex.quote(str(common_dir)))
    if "{bare_repo}" in command:
        bare_repo = tmp_path / "bare.git"
        git_env = {key: value for key, value in os.environ.items()
                   if not key.startswith(("GIT_", "CODETEAM_", "CT_", "PYTHON"))}
        git_env.update({"HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1"})
        subprocess.run(["git", "init", "--bare", str(bare_repo)], env=git_env, capture_output=True, check=True)
        subprocess.run(["git", f"--git-dir={bare_repo}", "config", "alias.zz", "update-ref"],
                       env=git_env, capture_output=True, check=True)
        command = command.replace("{bare_repo}", shlex.quote(str(bare_repo)))
    check_pretool(session, command, refused, token, not command.startswith("rm "))


@pytest.mark.parametrize("session,command,refused,token", [
    pytest.param("lane", "jj bookmark set -B zone/x -r @-", True, "zone/x", id="set-backwards-short"),
    pytest.param("lane", "jj bookmark set --allow-backwards zone/x -r @-", True, "zone/x", id="set-backwards-long"),
    pytest.param("lane", "jj bookmark set --allow zone/x -r @-", True, "zone/x", id="set-backwards-abbrev"),
    pytest.param("lane", "jj b s -B zone/x -r @-", True, "zone/x", id="set-alias"),
    pytest.param("lane", "jj bookmark move -B zone/x --to @-", True, "zone/x", id="move-backwards-short"),
    pytest.param("lane", "jj b m zone/x --allow-backwards --to @-", True, "zone/x", id="move-backwards-alias"),
    pytest.param("lane", "jj bookmark move --from @- --to @", True, "--from", id="move-implicit-names"),
    pytest.param("lane", "jj bookmark delete zone/x", True, "zone/x", id="delete"),
    pytest.param("lane", "jj b d zone/x", True, "zone/x", id="delete-alias"),
    pytest.param("lane", "jj bookmark forget zone/x", True, "zone/x", id="forget"),
    pytest.param("lane", "jj b f zone/x", True, "zone/x", id="forget-alias"),
    pytest.param("lane", "jj bookmark rename zone/x other", True, "zone/x", id="rename-source"),
    pytest.param("lane", "jj bookmark rename other zone/x", True, "zone/x", id="rename-destination"),
    pytest.param("lane", "jj bookmark delete 'glob:zone/*'", True, "glob:zone/*", id="delete-glob-pattern"),
    pytest.param("lane", "jj bookmark delete 'zone/*'", True, "zone/*", id="delete-bare-glob"),
    pytest.param("lane", "jj bookmark forget '*'", True, "*", id="forget-all-glob"),
    pytest.param("lane", "jj bookmark delete 'substring:one/'", True, "substring:one/", id="delete-substring"),
    pytest.param("lane", "jj bookmark delete exact:zone/x", True, "exact:zone/x", id="delete-exact"),
    pytest.param("lane", "jj bookmark delete Zone/X", True, "Zone/X", id="delete-case"),
    pytest.param("lane", "jj -R /tmp/r bookmark delete zone/x", True, "zone/x", id="global-repository"),
    pytest.param("lane", "jj bookmark delete zone/x -R /tmp/r", True, "zone/x", id="trailing-repository"),
    pytest.param("lane", "jj config set --repo aliases.zz '[\"bookmark\",\"delete\",\"zone/x\"]'", True, "aliases.zz", id="config-set-alias-delete"),
    pytest.param("lane", "jj config set --user aliases.zz '[\"b\",\"d\",\"zone/x\"]'", True, "aliases.zz", id="config-set-alias-short"),
    pytest.param("lane", "jj config set --repo aliases.zd '[\"bookmark\",\"delete\"]'", True, "aliases.zd", id="config-set-alias-no-name"),
    pytest.param("lane", "jj config set --repo aliases.ll '[\"log\",\"-r\",\"zone/x\"]'", False, None, id="allow-config-alias-log"),
    pytest.param("lane", "jj config set --repo aliases.bl '[\"bookmark\",\"list\"]'", False, None, id="allow-config-alias-list"),
    pytest.param("lane", "jj config set --repo aliases '{zz = [\"bookmark\",\"delete\",\"zone/x\"]}'", True, "aliases.zz", id="config-set-alias-table"),
    pytest.param("lane", "jj config set --repo aliases '{ll = [\"log\"]}'", False, None, id="allow-config-alias-table"),
    pytest.param("lane", "jj config set --repo aliases.zz '{definition = [\"bookmark\",\"delete\",\"zone/x\"]}'", True, "aliases.zz", id="config-set-alias-definition"),
    pytest.param("lane", "jj config set --repo aliases '{zz = {definition = [\"bookmark\",\"delete\",\"zone/x\"]}}'", True, "aliases.zz", id="config-set-alias-table-definition"),
    pytest.param("lane", "jj config set --repo aliases.ll '{definition = [\"log\"]}'", False, None, id="allow-config-alias-definition"),
    pytest.param("lane", "jj config set --repo '\"aliases\".zz' '[\"bookmark\",\"delete\",\"zone/x\"]'", True, '"aliases".zz', id="config-set-alias-quoted-key"),
    pytest.param("lane", "jj config set --repo aliases.zz.definition '[\"bookmark\",\"delete\",\"zone/x\"]'", True, "aliases.zz", id="config-set-alias-definition-key"),
    pytest.param("lane", "jj config set --repo user.name x", False, None, id="allow-config-other"),
    pytest.param("lane", "jj bookmark move zone/x --to @-", False, None, id="allow-move-without-backwards"),
    pytest.param("lane", "jj bookmark set zone/x -r @", False, None, id="allow-set-without-backwards"),
    pytest.param("lane", "jj bookmark set mine -r @ -B", False, None, id="allow-set-other-backwards"),
    pytest.param("lane", "jj bookmark move mine --to @", False, None, id="allow-move-other"),
    pytest.param("lane", "jj bookmark delete mine", False, None, id="allow-delete-other"),
    pytest.param("lane", "jj bookmark list", False, None, id="allow-list"),
    pytest.param("lane", "jj bookmark create zone/new -r @", False, None, id="allow-create-zone"),
    pytest.param("lane", "jj log -r zone/x", False, None, id="allow-log-zone"),
    pytest.param("lane", "jj bookmark delete exact:mine", False, None, id="allow-delete-exact-other"),
    pytest.param("orc", "jj bookmark delete zone/x", False, None, id="orc-delete"),
    pytest.param("orc", "jj bookmark set -B zone/x -r @-", False, None, id="orc-set-backwards"),
])
def test_jj_ref_moves(check_pretool, session, command, refused, token):
    check_pretool(session, command, refused, token, False)
