# codechi:test rit
# Both command tables and their shared hook setup stay together to cover the ref-move contract.
from dan.paths.env_name import env_name
from dan.testing.hooks import INHERITED_PREFIXES
import json
import os
from pathlib import Path
import shlex
from types import SimpleNamespace

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"
PRIOR = "The prior line is frozen"
ZONE = "may not move its zone ref"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The request tree and its git repo, built once for the module; the sessions differ only in env."""
    home = tmp_path_factory.mktemp("ref-moves") / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    (team / "team.toml").write_text("")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith((*INHERITED_PREFIXES, "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), env_name('CODETEAM_MANIFEST'): str(team / "team.toml")})
    (team / "zwt/other").mkdir(parents=True)
    (request / "packages").mkdir()
    (request / "packages/fixture").write_text("fixture\n")
    (request / ".git").mkdir()
    return SimpleNamespace(home=home, team=team, request=request, env=env)


@pytest.fixture
def check_pretool(run_hook, built, tmp_path):
    # The hook writes only its audit log: remove it so each case reads its own.
    log = built.home / ".claude/audit/hook-events.log"
    log.unlink(missing_ok=True)

    def check(session, command, refused, token, git, global_config=None):
        env = dict(built.env, **{env_name('CODETEAM_SESSION'): session})
        if global_config:
            env["GIT_CONFIG_GLOBAL"] = str(global_config)
        if session in ("lane", "foreign"):
            env.update({env_name('CODETEAM_SWT'): str(built.team / "workcrews/zone/swt"),
                        env_name('CODETEAM_SESSION'): "zone", env_name('CODETEAM_ZONE'): "zone", env_name('CODETEAM_OWNS'): "zone",
                        env_name('CODETEAM_HOME'): str(built.home / "devlop/codeteam")})
        cwd = built.team / "zwt/other" if session == "foreign" else built.request
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd)}
        result = run_hook(HOOK, ("pretool",), input=json.dumps(payload), env=env, extra=tmp_path)
        assert not log.exists() or "error_fail_open" not in log.read_text()
        assert result.returncode == (2 if refused else 0), result.stderr
        if refused:
            assert result.stderr.startswith("Zone guard:")
            parts = token if isinstance(token, tuple) else (token,)
            for part in parts:
                assert part in result.stderr
            for shown, hidden in ((PRIOR, ZONE), (ZONE, PRIOR)):
                if shown in parts:
                    assert hidden not in result.stderr
            if git:
                assert "outside zone" not in result.stderr
        else:
            assert result.stderr == ""
    return check


@pytest.mark.parametrize("session,command,refused,token", [
    pytest.param("lane", "git update-ref refs/heads/prior-1.x HEAD", True, ("refs/heads/prior-1.x", PRIOR, "ask creator"), id="prior-update-ref-full"),
    pytest.param("lane", "git update-ref prior-1.x HEAD", True, ("prior-1.x", PRIOR), id="prior-update-ref-short"),
    pytest.param("lane", "git update-ref heads/prior-1.x HEAD", True, ("heads/prior-1.x", PRIOR), id="prior-update-ref-heads"),
    pytest.param("lane", "git update-ref -d refs/heads/prior-2.3.x", True, ("refs/heads/prior-2.3.x", PRIOR), id="prior-update-ref-delete"),
    pytest.param("lane", "git update-ref refs/heads/PrIoR-1.X HEAD", True, ("refs/heads/PrIoR-1.X", PRIOR), id="prior-update-ref-case"),
    pytest.param("lane", "git update-ref refs/heads/zone/x HEAD~1", True, ("refs/heads/zone/x", "codeteam-land join"), id="update-ref-full"),
    pytest.param("lane", "git update-ref zone/x HEAD", True, "zone/x", id="update-ref-short"),
    pytest.param("lane", "git update-ref heads/zone/x HEAD", True, "heads/zone/x", id="update-ref-heads"),
    pytest.param("lane", "git update-ref -d refs/heads/zone/x", True, "refs/heads/zone/x", id="update-ref-delete"),
    pytest.param("lane", "git update-ref -m why refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="update-ref-message"),
    pytest.param("lane", "git update-ref --no-deref refs/heads/zone/x HEAD", True, "refs/heads/zone/x", id="update-ref-no-deref"),
    pytest.param("lane", "git update-ref --stdin", True, "--stdin", id="update-ref-stdin"),
    pytest.param("lane", "git update-ref refs/heads/Zone/X HEAD", True, "refs/heads/Zone/X", id="update-ref-case"),
    pytest.param("lane", "git branch -D prior-1.x", True, ("prior-1.x", PRIOR), id="prior-branch-delete-force"),
    pytest.param("lane", "git branch -f prior-1.x HEAD~1", True, ("prior-1.x", PRIOR), id="prior-branch-force"),
    pytest.param("lane", "git branch -m prior-1.x other", True, ("prior-1.x", PRIOR), id="prior-branch-move-source"),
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
    pytest.param("lane", "git checkout -B prior-1.x", True, ("prior-1.x", PRIOR), id="prior-checkout-force-create"),
    pytest.param("lane", "git switch -C prior-1.x", True, ("prior-1.x", PRIOR), id="prior-switch-force-create"),
    pytest.param("lane", "git checkout -B zone/x", True, "zone/x", id="checkout-force-create"),
    pytest.param("lane", "git switch -C zone/x", True, "zone/x", id="switch-force-create-short"),
    pytest.param("lane", "git switch --force-create zone/x", True, "zone/x", id="switch-force-create-long"),
    pytest.param("lane", "git worktree add -B zone/x ../p", True, "zone/x", id="worktree-force-create"),
    pytest.param("lane", "git push . HEAD:prior-1.x", True, ("prior-1.x", PRIOR), id="prior-push-local-destination"),
    pytest.param("lane", "git push origin +HEAD:refs/heads/prior-1.x", True, ("refs/heads/prior-1.x", PRIOR), id="prior-push-force-destination"),
    pytest.param("lane", "git push --delete origin prior-1.x", True, ("prior-1.x", PRIOR), id="prior-push-delete"),
    pytest.param("lane", "git fetch . +mine:refs/heads/prior-1.x", True, ("refs/heads/prior-1.x", PRIOR), id="prior-fetch-force-destination"),
    pytest.param("lane", "git fetch origin '+refs/heads/prior-*:refs/heads/prior-*'", True, ("refs/heads/prior-*", ZONE), id="prior-fetch-glob"),
    pytest.param("lane", "git push origin 'refs/heads/pri*:refs/heads/pri*'", True, ("refs/heads/pri*", ZONE), id="prior-push-glob"),
    pytest.param("lane", "git config alias.zz 'update-ref refs/heads/prior-1.x HEAD'", True, ("refs/heads/prior-1.x", PRIOR), id="prior-config-alias"),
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
    pytest.param("lane", "git config alias.zz '!git update-ref refs/heads/zone/x HEAD'", True, ("refs/heads/zone/x", "codeteam-land join"), id="config-alias-shell"),
    pytest.param("lane", 'git config alias.zz \'!git update-ref refs/heads/"zone"/x HEAD\'', True, "refs/heads/zone/x", id="b1-shell-quoted-ref"),
    pytest.param("lane", r"git config alias.zz '!git update-ref refs/heads/zo\ne/x HEAD'", True, "refs/heads/zone/x", id="b1-shell-escaped-ref"),
    pytest.param("lane", "git config alias.zz '!git branch -D $Z'", True, ("$Z", "literal words"), id="b2-shell-variable-ref"),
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
    pytest.param("lane", "git -c alias.zz=status -c include.path={alias_config} zz", True, "refs/heads/zone/x", id="include-after-alias"),
    pytest.param("lane", "git -c alias.zz=status -c 'alias.a=-c include.path={alias_config} zz' a", True, "refs/heads/zone/x", id="expansion-include-after-alias"),
    pytest.param("lane", "git -c include.path={alias_config} -c alias.zz=status zz", True, "include.path", id="alias-after-include-refused"),
    pytest.param("lane", "printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > zone.cfg && git -c include.path=zone.cfg zz", True,
                 ("include.path", "`zz`"), id="include-alias-file-written-on-line"),
    pytest.param("lane", "git -c include.path=/nonexistent/f zz", True,
                 ("include.path", "`zz`"), id="include-unresolved-alias"),
    pytest.param("lane", "git -c include.path=/nonexistent/f status", True, ("include.path", "run git without redirected config"), id="include-builtin-status-refused"),
    pytest.param("lane", "git -c include.path={safe_alias_config} zz", True, "include.path", id="include-resolved-alias-overwritable"),
    pytest.param("lane", "git -c alias.b=status -c 'alias.a=-cinclude.path={alias_config} b' a", True,
                 "include.path", id="glued-expansion-include"),
    pytest.param("lane", "printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > {safe_alias_config} && git -c include.path={safe_alias_config} zz",
                 True, "include.path", id="include-resolved-alias-overwritten-on-line"),
    *[
        pytest.param("lane", command, True, "include.path", id=f"r4-3b-lane-{form}")
        for form, command in (
            ("count", "printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > i.cfg && GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=i.cfg git zz"),
            ("parameters", "printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > i.cfg && GIT_CONFIG_PARAMETERS=\"'include.path=i.cfg'\" git zz"),
        )
    ],
    *[
        pytest.param("lane", f"printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > g.cfg && {variable}=g.cfg git zz",
                     True, variable, id=f"r4-4-lane-{variable.lower()}")
        for variable in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")
    ],
    pytest.param("lane", "HOME=/tmp/x git status", True, "HOME", id="r4-4-lane-home-builtin-refused"),
    pytest.param("lane", 'echo patch | frob "git -c alias.zap=\'!git apply\' zap"', True,
                 "cannot follow: use git apply FILE", id="r4-6-lane-runner-route"),
    pytest.param("lane", "export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0='update-ref refs/heads/zone/x HEAD'; git zz",
                 True, "refs/heads/zone/x", id="r4-2-lane-export-alias"),
    pytest.param("lane", 'frob "export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0=\'update-ref refs/heads/zone/x HEAD\'; git zz"',
                 True, "refs/heads/zone/x", id="r4-2-lane-runner-export-alias"),
    pytest.param("lane", "git config alias.zz update-ref && git -c include.path=/nonexistent/f zz refs/heads/zone/x HEAD", True,
                 "refs/heads/zone/x", id="line-config-with-include"),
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
    pytest.param("lane", "git update-ref refs/heads/develop-1.x HEAD", False, None, id="prior-allow-update-develop"),
    pytest.param("lane", "git branch -f candidate/x HEAD~1", False, None, id="prior-allow-branch-candidate"),
    pytest.param("lane", "git push origin HEAD:develop-1.x", False, None, id="prior-allow-push-develop"),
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
    pytest.param("lane", "{safe_global}git config alias.zz 'update-ref refs/heads/zone/x HEAD' && git -c include.path=/nonexistent/f zz", True, "refs/heads/zone/x", id="r4r-R1-line-alias-over-global"),
    pytest.param("lane", "git config alias.zz status && printf '[alias]\\n zz = update-ref refs/heads/zone/x HEAD\\n' > i.cfg && git -c include.path=i.cfg zz", True,
                 ("include.path", "`zz`"), id="r4r-R2-file-include-over-line"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL={alias_config}; export GIT_CONFIG_GLOBAL; git zz", True, "GIT_CONFIG_GLOBAL", id="r4r-R3-assignment-export"),
    pytest.param("lane", 'eval "export GIT_CONFIG_GLOBAL={alias_config}"; git zz', True, "GIT_CONFIG_GLOBAL", id="r4r-R3-eval-export"),
    pytest.param("lane", "f() { git zz; }; export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zz GIT_CONFIG_VALUE_0='update-ref refs/heads/zone/x HEAD'; f", True, "refs/heads/zone/x", id="r4r-R3-function-later-export"),
    pytest.param("lane", 'f() { git zz; }; eval "export GIT_CONFIG_GLOBAL=g.cfg"; f', True, "GIT_CONFIG_GLOBAL", id="r5-function-eval-export"),
    pytest.param("lane", "f() { git zz; }; GIT_CONFIG_GLOBAL=g.cfg f", True, "GIT_CONFIG_GLOBAL", id="r5-function-prefix"),
    pytest.param("lane", "f() { git zz; }; set -a; GIT_CONFIG_GLOBAL=g.cfg; f", True, "GIT_CONFIG_GLOBAL", id="r5-function-allexport"),
    pytest.param("lane", 'sh -c \'f() { git zz; }; eval "export GIT_CONFIG_GLOBAL=g.cfg"; f\'', True, "GIT_CONFIG_GLOBAL", id="r5-shell-function-eval-export"),
    pytest.param("lane", 'trap \'git zz\' EXIT; eval "export GIT_CONFIG_GLOBAL=g.cfg"', True, "GIT_CONFIG_GLOBAL", id="r5-trap-eval-export"),
    pytest.param("lane", 'V=GIT_CONFIG_GLOBAL; export "$V=g.cfg"; git zz', True, "GIT_CONFIG_GLOBAL", id="r5-dynamic-export"),
    pytest.param("lane", ". ./pre.sh; git zz", True, "GIT_CONFIG_GLOBAL", id="r5-source-unknown"),
    pytest.param("lane", "HOME=/tmp/x; git zz", True, "HOME", id="r5-home-assignment"),
    pytest.param("lane", "read HOME < f; git zz", True, "HOME", id="r5-home-read"),
    pytest.param("lane", 'eval "echo $X"; git zz', True, "GIT_CONFIG_GLOBAL", id="r5-eval-unknown"),
    pytest.param("lane", ". ./pre.sh; git status", True, "GIT_CONFIG_GLOBAL", id="r5-source-builtin"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL=g.cfg git status", True, "GIT_CONFIG_GLOBAL", id="r5-global-builtin"),
    pytest.param("lane", "GIT_CONFIG_SYSTEM=g.cfg git status", True, "GIT_CONFIG_SYSTEM", id="r79-system-builtin"),
    pytest.param("lane", "GIT_CONFIG=g.cfg git status", True, "GIT_CONFIG", id="r79-config-builtin"),
    pytest.param("lane", "GIT_CONFIG_PARAMETERS=\"'include.path=i.cfg'\" git status", True, "include.path", id="r79-parameters-include-builtin"),
    pytest.param("lane", "GIT_DIR={common_dir} git zz", False, None, id="r79-allow-env-git-dir-literal"),
    pytest.param("lane", "export XDG_CONFIG_HOME=/tmp/x; git log", True, "XDG_CONFIG_HOME", id="r5-xdg-export-builtin"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status", True, "include.path", id="r5-env-include-builtin"),
    pytest.param("lane", "git -c alias.zz='-c include.path=f status' zz", True, "include.path", id="r5-alias-include-builtin"),
    pytest.param("lane", "HOME=/tmp/x; git status", True, "HOME", id="r5-home-assignment-builtin"),
    pytest.param("lane", 'eval "echo hi"; git zz', False, None, id="r5-allow-eval-literal"),
    pytest.param("lane", "export FOO=bar; git zz", False, None, id="r5-allow-unrelated-export"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL+=g.cfg git zz", True, "GIT_CONFIG_GLOBAL", id="r5r-append-prefix"),
    pytest.param("lane", "export GIT_CONFIG_GLOBAL+=g.cfg; git zz", True, "GIT_CONFIG_GLOBAL", id="r5r-append-export"),
    pytest.param("lane", 'V=GIT_CONFIG_GLOBAL; set -a; read "$V" <<< g.cfg; git zz', True, "GIT_CONFIG_GLOBAL", id="r5r-dynamic-read"),
    pytest.param("lane", "frob bookmark delete zone/x", False, None, id="allow-unknown-bookmark-delete"),
    pytest.param("foreign", "frob status", False, None, id="allow-unknown-foreign-folder"),
])
def test_git_ref_moves(tmp_path, check_pretool, session, command, refused, token):
    global_config = None
    if "{safe_global}" in command:
        global_config = tmp_path / ".gitconfig"
        global_config.write_text("[alias]\n    zz = status\n")
        command = command.replace("{safe_global}", "")
    if "{alias_config}" in command or "{alias_home}" in command:
        alias_home = tmp_path / "alias-home"
        alias_home.mkdir()
        alias_config = alias_home / ".gitconfig"
        alias_config.write_text("[alias]\n    zz = update-ref refs/heads/zone/x HEAD\n")
        command = command.replace("{alias_config}", shlex.quote(str(alias_config)))
        command = command.replace("{alias_home}", shlex.quote(str(alias_home)))
    if "{safe_alias_config}" in command:
        safe_alias_config = tmp_path / "safe-home" / ".gitconfig"
        safe_alias_config.parent.mkdir()
        safe_alias_config.write_text("[alias]\n    zz = status\n")
        command = command.replace("{safe_alias_config}", shlex.quote(str(safe_alias_config)))
    if "{common_dir}" in command:
        common_dir = tmp_path / "common"
        common_dir.mkdir()
        (common_dir / "config").write_text("[core]\n    repositoryformatversion = 0\n")
        command = command.replace("{common_dir}", shlex.quote(str(common_dir)))
    if "{bare_repo}" in command:
        bare_repo = tmp_path / "bare.git"
        bare_repo.mkdir()
        (bare_repo / "config").write_text("[alias]\nzz = update-ref\n")
        command = command.replace("{bare_repo}", shlex.quote(str(bare_repo)))
    check_pretool(session, command, refused, token, not command.startswith("rm "), global_config)

