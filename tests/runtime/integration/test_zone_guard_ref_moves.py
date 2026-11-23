# Both command tables and their shared hook setup stay together to cover the ref-move contract.
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


def _check_pretool(tmp_path, session, command, refused):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    (team / "team.toml").write_text("")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SESSION": session,
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    if session == "lane":
        env.update({"CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                    "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                    "CODETEAM_HOME": str(home / "devlop/codeteam")})
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == (2 if refused else 0), result.stderr
    if refused:
        assert result.stderr.startswith("Zone guard:")
    else:
        assert result.stderr == ""


@pytest.mark.parametrize("session,command,refused", [
    pytest.param("lane", "git update-ref refs/heads/zone/x HEAD~1", True, id="update-ref-full"),
    pytest.param("lane", "git update-ref zone/x HEAD", True, id="update-ref-short"),
    pytest.param("lane", "git update-ref heads/zone/x HEAD", True, id="update-ref-heads"),
    pytest.param("lane", "git update-ref -d refs/heads/zone/x", True, id="update-ref-delete"),
    pytest.param("lane", "git update-ref -m why refs/heads/zone/x HEAD", True, id="update-ref-message"),
    pytest.param("lane", "git update-ref --no-deref refs/heads/zone/x HEAD", True, id="update-ref-no-deref"),
    pytest.param("lane", "git update-ref --stdin", True, id="update-ref-stdin"),
    pytest.param("lane", "git update-ref refs/heads/Zone/X HEAD", True, id="update-ref-case"),
    pytest.param("lane", "git branch -f zone/x HEAD~1", True, id="branch-force-short"),
    pytest.param("lane", "git branch --force zone/x HEAD~1", True, id="branch-force-long"),
    pytest.param("lane", "git branch --forc zone/x HEAD~1", True, id="branch-force-abbrev"),
    pytest.param("lane", "git branch -fq zone/x HEAD~1", True, id="branch-force-bundled"),
    pytest.param("lane", "git branch zone/x -f HEAD~1", True, id="branch-force-after-name"),
    pytest.param("lane", "git branch -D zone/x", True, id="branch-delete-force"),
    pytest.param("lane", "git branch -d zone/x", True, id="branch-delete-short"),
    pytest.param("lane", "git branch --delete zone/x", True, id="branch-delete-long"),
    pytest.param("lane", "git branch -M mine zone/x", True, id="branch-move-force-destination"),
    pytest.param("lane", "git branch -m zone/x other", True, id="branch-move-source"),
    pytest.param("lane", "git branch --move zone/x other", True, id="branch-move-long"),
    pytest.param("lane", "git branch -C mine zone/x", True, id="branch-copy-force"),
    pytest.param("lane", "git branch --copy mine zone/x", True, id="branch-copy-long"),
    pytest.param("lane", "git symbolic-ref HEAD refs/heads/zone/x", True, id="symbolic-ref-destination"),
    pytest.param("lane", "git symbolic-ref refs/heads/zone/x refs/heads/mine", True, id="symbolic-ref-source"),
    pytest.param("lane", "git checkout -B zone/x", True, id="checkout-force-create"),
    pytest.param("lane", "git switch -C zone/x", True, id="switch-force-create-short"),
    pytest.param("lane", "git switch --force-create zone/x", True, id="switch-force-create-long"),
    pytest.param("lane", "git worktree add -B zone/x ../p", True, id="worktree-force-create"),
    pytest.param("lane", "git push . HEAD:zone/x", True, id="push-local-destination"),
    pytest.param("lane", "git push origin +HEAD:refs/heads/zone/x", True, id="push-force-destination"),
    pytest.param("lane", "git push origin zone/x", True, id="push-same-name"),
    pytest.param("lane", "git push --delete origin zone/x", True, id="push-delete-long"),
    pytest.param("lane", "git push -d origin zone/x", True, id="push-delete-short"),
    pytest.param("lane", "git fetch . +mine:refs/heads/zone/x", True, id="fetch-force-destination"),
    pytest.param("lane", "git fetch . --stdin", True, id="fetch-stdin"),
    pytest.param("lane", "git fetch origin '+refs/heads/*:refs/heads/*'", True, id="fetch-glob-heads"),
    pytest.param("lane", "git fetch origin 'refs/*:refs/*'", True, id="fetch-glob-all"),
    pytest.param("lane", "git push origin 'refs/heads/*:refs/heads/*'", True, id="push-glob"),
    pytest.param("lane", "git config alias.zz 'update-ref refs/heads/zone/x HEAD'", True, id="config-alias-set"),
    pytest.param("lane", "git config --global alias.zz 'branch -D zone/x'", True, id="config-alias-global"),
    pytest.param("lane", "git config set alias.zz 'update-ref refs/heads/zone/x HEAD'", True, id="config-set-alias"),
    pytest.param("lane", "git config alias.zz '!git update-ref refs/heads/zone/x HEAD'", True, id="config-alias-shell"),
    pytest.param("lane", "git -C /tmp update-ref refs/heads/zone/x HEAD", True, id="global-C"),
    pytest.param("lane", "git -c user.name=a branch -f zone/x HEAD", True, id="global-config"),
    pytest.param("lane", "git --git-dir=/tmp/g update-ref refs/heads/zone/x HEAD", True, id="global-git-dir"),
    pytest.param("lane", "git --no-pager branch -D zone/x", True, id="global-no-pager"),
    pytest.param("lane", "git -c alias.ur=update-ref ur refs/heads/zone/x HEAD", True, id="global-alias"),
    pytest.param("lane", "git -c 'alias.zz=!git update-ref refs/heads/zone/x HEAD' zz", True, id="global-shell-alias"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0='update-ref refs/heads/zone/x HEAD' git zz", True, id="env-config-count"),
    pytest.param("lane", "GIT_CONFIG_PARAMETERS=\"'alias.zz=update-ref refs/heads/zone/x HEAD'\" git zz", True, id="env-config-parameters"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL={alias_config} git zz", True, id="env-config-global"),
    pytest.param("lane", "HOME={alias_home} git zz", True, id="env-home"),
    pytest.param("lane", "GIT_COMMON_DIR=$x git zz", True, id="env-common-dir-variable"),
    pytest.param("lane", "HOME=~/x git zz", True, id="env-home-tilde"),
    pytest.param("lane", "GIT_COMMON_DIR={common_dir} git status", False, id="allow-env-common-dir-literal"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0=status git zz", False, id="allow-env-config-other"),
    pytest.param("lane", "git update-ref refs/heads/mine HEAD", False, id="allow-update-ref-other"),
    pytest.param("lane", "git update-ref refs/heads/mine zone/x", False, id="allow-update-ref-zone-value"),
    pytest.param("lane", "git branch -f mine HEAD", False, id="allow-branch-force-other"),
    pytest.param("lane", "git branch -f mine zone/x", False, id="allow-branch-zone-start-point"),
    pytest.param("lane", "git branch -D mine", False, id="allow-branch-delete-other"),
    pytest.param("lane", "git branch --list 'zone/*'", False, id="allow-branch-list"),
    pytest.param("lane", "git symbolic-ref HEAD", False, id="allow-symbolic-ref-read"),
    pytest.param("lane", "git symbolic-ref HEAD refs/heads/mine", False, id="allow-symbolic-ref-other"),
    pytest.param("lane", "git checkout -B mine zone/x", False, id="allow-checkout-zone-start-point"),
    pytest.param("lane", "git push origin HEAD:mine", False, id="allow-push-other"),
    pytest.param("lane", "git fetch origin zone/x", False, id="allow-fetch-zone-source"),
    pytest.param("lane", "git fetch origin 'refs/heads/*:refs/remotes/origin/*'", False, id="allow-fetch-glob-remotes"),
    pytest.param("lane", "git config alias.st status", False, id="allow-config-alias-other"),
    pytest.param("lane", "git config alias.zz 'branch -f mine HEAD'", False, id="allow-config-alias-mine"),
    pytest.param("lane", "git log zone/x", False, id="allow-log"),
    pytest.param("lane", "git branch -f zone-x HEAD", False, id="allow-zone-dash"),
    pytest.param("lane", "git update-ref refs/heads/notzone/x HEAD", False, id="allow-notzone"),
    pytest.param("orc", "git update-ref refs/heads/zone/x HEAD~1", False, id="orc-update-ref"),
    pytest.param("orc", "git branch -f zone/x HEAD~1", False, id="orc-branch-force"),
])
def test_git_ref_moves(tmp_path, session, command, refused):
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
    _check_pretool(tmp_path, session, command, refused)


@pytest.mark.parametrize("session,command,refused", [
    pytest.param("lane", "jj bookmark set -B zone/x -r @-", True, id="set-backwards-short"),
    pytest.param("lane", "jj bookmark set --allow-backwards zone/x -r @-", True, id="set-backwards-long"),
    pytest.param("lane", "jj bookmark set --allow zone/x -r @-", True, id="set-backwards-abbrev"),
    pytest.param("lane", "jj b s -B zone/x -r @-", True, id="set-alias"),
    pytest.param("lane", "jj bookmark move -B zone/x --to @-", True, id="move-backwards-short"),
    pytest.param("lane", "jj b m zone/x --allow-backwards --to @-", True, id="move-backwards-alias"),
    pytest.param("lane", "jj bookmark move --from @- --to @", True, id="move-implicit-names"),
    pytest.param("lane", "jj bookmark delete zone/x", True, id="delete"),
    pytest.param("lane", "jj b d zone/x", True, id="delete-alias"),
    pytest.param("lane", "jj bookmark forget zone/x", True, id="forget"),
    pytest.param("lane", "jj b f zone/x", True, id="forget-alias"),
    pytest.param("lane", "jj bookmark rename zone/x other", True, id="rename-source"),
    pytest.param("lane", "jj bookmark rename other zone/x", True, id="rename-destination"),
    pytest.param("lane", "jj bookmark delete 'glob:zone/*'", True, id="delete-glob-pattern"),
    pytest.param("lane", "jj bookmark delete 'zone/*'", True, id="delete-bare-glob"),
    pytest.param("lane", "jj bookmark forget '*'", True, id="forget-all-glob"),
    pytest.param("lane", "jj bookmark delete 'substring:one/'", True, id="delete-substring"),
    pytest.param("lane", "jj bookmark delete exact:zone/x", True, id="delete-exact"),
    pytest.param("lane", "jj bookmark delete Zone/X", True, id="delete-case"),
    pytest.param("lane", "jj -R /tmp/r bookmark delete zone/x", True, id="global-repository"),
    pytest.param("lane", "jj bookmark delete zone/x -R /tmp/r", True, id="trailing-repository"),
    pytest.param("lane", "jj config set --repo aliases.zz '[\"bookmark\",\"delete\",\"zone/x\"]'", True, id="config-set-alias-delete"),
    pytest.param("lane", "jj config set --user aliases.zz '[\"b\",\"d\",\"zone/x\"]'", True, id="config-set-alias-short"),
    pytest.param("lane", "jj config set --repo aliases.zd '[\"bookmark\",\"delete\"]'", True, id="config-set-alias-no-name"),
    pytest.param("lane", "jj config set --repo aliases.ll '[\"log\",\"-r\",\"zone/x\"]'", False, id="allow-config-alias-log"),
    pytest.param("lane", "jj config set --repo aliases.bl '[\"bookmark\",\"list\"]'", False, id="allow-config-alias-list"),
    pytest.param("lane", "jj config set --repo aliases '{zz = [\"bookmark\",\"delete\",\"zone/x\"]}'", True, id="config-set-alias-table"),
    pytest.param("lane", "jj config set --repo aliases '{ll = [\"log\"]}'", False, id="allow-config-alias-table"),
    pytest.param("lane", "jj config set --repo aliases.zz '{definition = [\"bookmark\",\"delete\",\"zone/x\"]}'", True, id="config-set-alias-definition"),
    pytest.param("lane", "jj config set --repo aliases '{zz = {definition = [\"bookmark\",\"delete\",\"zone/x\"]}}'", True, id="config-set-alias-table-definition"),
    pytest.param("lane", "jj config set --repo aliases.ll '{definition = [\"log\"]}'", False, id="allow-config-alias-definition"),
    pytest.param("lane", "jj config set --repo '\"aliases\".zz' '[\"bookmark\",\"delete\",\"zone/x\"]'", True, id="config-set-alias-quoted-key"),
    pytest.param("lane", "jj config set --repo aliases.zz.definition '[\"bookmark\",\"delete\",\"zone/x\"]'", True, id="config-set-alias-definition-key"),
    pytest.param("lane", "jj config set --repo user.name x", False, id="allow-config-other"),
    pytest.param("lane", "jj bookmark move zone/x --to @-", False, id="allow-move-without-backwards"),
    pytest.param("lane", "jj bookmark set zone/x -r @", False, id="allow-set-without-backwards"),
    pytest.param("lane", "jj bookmark set mine -r @ -B", False, id="allow-set-other-backwards"),
    pytest.param("lane", "jj bookmark move mine --to @", False, id="allow-move-other"),
    pytest.param("lane", "jj bookmark delete mine", False, id="allow-delete-other"),
    pytest.param("lane", "jj bookmark list", False, id="allow-list"),
    pytest.param("lane", "jj bookmark create zone/new -r @", False, id="allow-create-zone"),
    pytest.param("lane", "jj log -r zone/x", False, id="allow-log-zone"),
    pytest.param("lane", "jj bookmark delete exact:mine", False, id="allow-delete-exact-other"),
    pytest.param("orc", "jj bookmark delete zone/x", False, id="orc-delete"),
    pytest.param("orc", "jj bookmark set -B zone/x -r @-", False, id="orc-set-backwards"),
])
def test_jj_ref_moves(tmp_path, session, command, refused):
    _check_pretool(tmp_path, session, command, refused)
