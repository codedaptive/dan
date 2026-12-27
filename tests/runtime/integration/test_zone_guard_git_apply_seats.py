# codechi:test zit
from zone_guard_git_apply_fixtures import judge_apply

import pytest


@pytest.mark.parametrize("session,command,name,expected,token", [
    *[
        pytest.param(seat, command, None, expected, token, id=f"sec-tilde-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command, expected, token in (
            ("stdin-double", 'git apply < "~/p.diff"', 2, "cannot read the diff"),
            ("stdin-single", "git apply < '~/p.diff'", 2, "cannot read the diff"),
            ("stdin-unquoted", "git apply < ~/p.diff", 0, ""),
            ("cd-double", 'cd "~/x" && git apply x.diff', 2, "unknown folder"),
            ("env-c", 'env -C "~/x" git apply x.diff', 2, "unknown folder"),
            ("cd-unquoted", "cd ~/x && git apply x.diff", 0, ""),
            ("env-c-unquoted", "env -C ~/x git apply x.diff", 0, ""),
            ("env-c-attached", "env -C~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("env-chdir-attached", "env --chdir=~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("sudo-d-attached", "sudo -D~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("sudo-chdir-attached", "sudo --chdir=~/x git apply x.diff; ls ~/x", 2, "SPEC.md"),
            ("pipe-double", 'cat "~/p.diff" | git apply', 2, "reading a pipe"),
            ("pipe-single", "cat '~/p.diff' | git apply", 2, "reading a pipe"),
            ("pipe-unquoted", "cat ~/p.diff | git apply", 0, ""),
        )
        if seat == "Kong" or not form.endswith("-attached")
    ],
    pytest.param("Kong", "env -C~/z env -C ~/y git apply x.diff", None, 2, "SPEC.md", id="sec-tilde-kong-chained-env"),
    pytest.param("Kong", "env -C~/z sudo -D ~/y git apply x.diff", None, 2, "SPEC.md", id="sec-tilde-kong-chained-sudo"),
    *[
        pytest.param(seat, command, None, 2, "`!` alias", id=f"r4-1-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command in (
            ("env-count-shell-alias", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo hi' git zap"),
            ("env-parameters-shell-alias", 'GIT_CONFIG_PARAMETERS="\'alias.zap=!echo hi\'" git zap'),
            ("parameters-over-count", 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0=status GIT_CONFIG_PARAMETERS="\'alias.zap=!echo hi\'" git zap'),
        )
    ],
    *[
        pytest.param(seat, "git zap", "config-shell", 2, "`!` alias", id=f"r4-1b-{seat.lower()}-config-shell-alias")
        for seat in ("Kong", "Docs")
    ],
    pytest.param("Kong", '''frob 'git -C "~/x" zap x.diff' ''', "literal-tilde-alias", 2, "SPEC.md",
                 id="kong-runner-git-c-quoted-tilde-repo-alias"),
    pytest.param("Kong", '''frob 'git --git-dir "~/x" zap x.diff' ''', "literal-tilde-alias", 2, "cannot read the alias",
                 id="kong-runner-git-dir-quoted-tilde-alias"),
    pytest.param("Kong", '''frob 'git --git-dir "~/x/.git" zap x.diff' ''', "home-tilde-shell-alias", 2, "`~/x/.git`",
                 id="kong-runner-git-dir-quoted-tilde-home-shell-alias"),
    pytest.param("Kong", "git -c alias.zap=apply zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias"),
    pytest.param("Kong", "git -c alias.a=b -c alias.b=apply a", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-chain"),
    pytest.param("Kong", "V=apply git --config-env alias.zap=V zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-config-env"),
    pytest.param("Kong", "git -c alias.zap='apply -p0' zap", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-alias-strip"),
    pytest.param("Kong", "git apply -C README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-context-value"),
    pytest.param("Kong", "git apply --exclude README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-exclude-value"),
    pytest.param("Kong", "git apply --include README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-include-value"),
    pytest.param("Kong", "git apply --whitespace README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-whitespace-value"),
    pytest.param("Kong", "git apply --build-fake-ancestor README.md", "/tmp/x/README.md", 2, "cannot read the diff", id="kong-ancestor-value"),
    pytest.param("Kong", "git apply", "b/$HOME/x", 2, "a name holding", id="kong-dollar-name"),
    pytest.param("Kong", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "include.path", id="kong-include-file-apply"),
    pytest.param("Docs", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "include.path", id="docs-include-file-apply"),
    pytest.param("Kong", "git lg", "config-log", 0, "", id="kong-no-stdin-config-log"),
    pytest.param("Orchestrator", "git apply change.diff", "file-config-apply", 2, "a name holding", id="orc-plain-apply-dollar-name"),
    pytest.param("Orchestrator", "git zap change.diff", "file-config-apply", 2, "a name holding", id="orc-config-file-apply"),
    pytest.param("Orchestrator", "git lg", "config-log", 0, "", id="orc-no-stdin-config-log"),
    pytest.param("Orchestrator", "git -c alias.zap=status -c include.path={config} zap change.diff", "include-apply", 2, "a name holding", id="orc-include-file-apply"),
    pytest.param("Orchestrator", "git -c alias.zap=status -c alias.a='-c include.path={config} zap' a change.diff", "include-apply", 2, "a name holding", id="orc-expansion-include-apply"),
    pytest.param("Kong", "git apply", "/tmp/$X/y", 2, "a name holding", id="kong-absolute-dollar-name"),
    pytest.param("Kong", "git apply", "b/../$X", 2, "a name holding", id="kong-climbing-dollar-name"),
    pytest.param("Kong", "git apply", "b/`id`/x", 2, "a name holding", id="kong-backtick-name"),
    pytest.param("Kong", "git apply", "b/x\0y", 2, "holding a NUL byte", id="kong-nul-name"),
    pytest.param("Kong", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="kong-pipe-shell-alias"),
    pytest.param("Kong", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="kong-pipe-unset-config-env"),
    pytest.param("Kong", "echo patch | git zap", None, 2, "an alias from git config the guard cannot read", id="kong-pipe-config-unknown"),
    pytest.param("Kong", "echo patch | git -c alias.b=status --config-env=alias.b=V b", None, 2, "`--config-env=alias.b=V`, an alias the guard cannot read", id="kong-pipe-shadowed-config-env"),
    pytest.param("Kong", "echo patch | git -c alias.b=status -c alias.a='--config-env=alias.b=V b' a", None, 2, "`--config-env=alias.b=V`, an alias the guard cannot read", id="kong-pipe-expansion-config-env"),
    pytest.param("Docs", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="docs-pipe-shell-alias"),
    pytest.param("Docs", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="docs-pipe-unset-config-env"),
    pytest.param("Docs", "echo patch | git zap", None, 2, "an alias from git config the guard cannot read", id="docs-pipe-config-unknown"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="kong-pipe-shadowed-include-config-env"),
    pytest.param("Docs", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-pipe-shadowed-include-config-env"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status -c include.path=f zap", None, 2, "include.path", id="kong-pipe-literal-include"),
    pytest.param("Kong", "echo patch | git -c alias.zap=status -c Include.Path=f zap", None, 2, "Include.Path", id="kong-pipe-literal-include-case"),
    pytest.param("Docs", "echo patch | V=f git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-pipe-prefix-set-include"),
    pytest.param("Kong", "echo patch | git -c alias.b=status -c alias.zap='-c include.path=f b' zap", None, 2, "include.path", id="kong-pipe-expansion-literal-include"),
    pytest.param("Widget", "echo patch | git -c alias.zap=status -c include.path=f zap", None, 2, "include.path", id="widget-pipe-literal-include"),
    pytest.param("Kong", "git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="kong-no-stdin-include-config-env"),
    pytest.param("Docs", "git -c alias.zap=status --config-env=include.path=V zap", None, 2, "include.path", id="docs-no-stdin-include-config-env"),
    pytest.param("Kong", "git -c include.path=f status", None, 2, "include.path", id="kong-no-stdin-literal-include"),
    pytest.param("Docs", "git -c include.path=f status", None, 2, "include.path", id="docs-no-stdin-literal-include"),
    pytest.param("Kong", "git -c alias.b=status -c alias.zap='-c include.path=f b' zap", None, 2, "include.path", id="kong-no-stdin-expansion-literal-include"),
    pytest.param("Kong", 'frob "git -c include.path=f status"', None, 2, "include.path", id="kong-runner-literal-include"),
    pytest.param("Kong", 'frob "git apply" < change.diff', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-stdin-workshop-patch"),
    pytest.param("Kong", 'frob "git apply ./~/p.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-patch-tilde"),
    pytest.param("Kong", 'frob "git apply change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-patch"),
    pytest.param("Kong", 'frob "git apply change.diff"', "b/README.md", 0, "",
                 id="kong-runner-file-in-walls-patch"),
    pytest.param("Kong", 'frob "git -c alias.zap=apply zap change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-alias-workshop-patch"),
    pytest.param("Kong", 'frob "git -c alias.zap=status zap change.diff"', "b/docs/design/SPEC.md", 0, "",
                 id="kong-runner-alias-status"),
    pytest.param("Kong", 'frob "git apply missing.diff"', None, 2, "the guard cannot read the diff",
                 id="kong-runner-missing-patch"),
    pytest.param("Kong", 'frob "git apply"', None, 2, "the guard cannot read the diff", id="kong-runner-bare-apply"),
    pytest.param("Kong", 'frob "git status"', "b/docs/design/SPEC.md", 0, "", id="kong-runner-status"),
    pytest.param("Kong", 'frob "git status" < change.diff', "b/docs/design/SPEC.md", 0, "",
                 id="kong-runner-stdin-status"),
    pytest.param("Kong", "git apply < change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-stdin-workshop-patch"),
    pytest.param("Kong", 'echo patch | frob "git apply"', None, 2,
                 "git apply or git am reading a pipe the guard cannot read", id="kong-runner-pipe-apply"),
    pytest.param("Kong", "git am -p1 < change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-stdin-workshop-am"),
    pytest.param("Kong", "git am -p1 change.diff", "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-top-level-file-workshop-am"),
    pytest.param("Kong", 'cd "$X" && git apply x.diff', None, 2, "folder",
                 id="ff-aub-unknown-cd-apply"),
    pytest.param("Kong", 'cd "$X" && git am x.mbox', None, 2, "folder",
                 id="ff-aub-unknown-cd-am"),
    pytest.param("Kong", 'frob "git am change.diff"', "b/docs/design/SPEC.md", 2, "SPEC.md",
                 id="kong-runner-file-workshop-am"),
    pytest.param("Designer-Dan", "git -c include.path=f status", None, 2,
                 "`-c include.path=f`: included config",
                 id="designer-no-stdin-literal-include-refused"),
    pytest.param("Designer-Dan", "git --config-env=include.path=V status", None, 2,
                 "`--config-env=include.path=V`: included config",
                 id="designer-no-stdin-include-config-env-refused"),
    pytest.param("Designer-Dan", "git -c includeIf.onbranch:x.path=f status", None, 2,
                 "`-c includeIf.onbranch:x.path=f`: included config",
                 id="designer-no-stdin-conditional-include-refused"),
    pytest.param("Designer-Dan", "git -c alias.zap='-c include.path=f status' zap", None, 2,
                 "`-c include.path=f`: included config", id="designer-no-stdin-expansion-include-refused"),
    pytest.param("Designer-Dan", "echo patch | git lg", "config-log", 2,
                 "runs an alias from git config the guard cannot read", id="designer-pipe-readable-config-alias"),
    pytest.param("Widget", "git -c include.path=f status", None, 2, "include.path", id="widget-no-stdin-literal-include"),
    pytest.param("Widget", "git zap", "config-include", 2, "include.path", id="widget-no-stdin-config-alias-include"),
    pytest.param("Designer-Dan", "echo patch | git -c alias.zap=status --config-env=include.path=V zap", None, 2, "`--config-env=include.path=V`, an alias the guard cannot read", id="designer-pipe-include-config-env"),
    pytest.param("Widget", "echo patch | git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="widget-pipe-shell-alias"),
    pytest.param("Widget", 'echo patch | frob "git -c alias.zap=\'!git apply\' zap"', None, 2, "`!` alias",
                 id="widget-runner-pipe-shell-alias"),
    pytest.param("Widget", 'echo x | frob "git status"', None, 0, "", id="widget-runner-pipe-status"),
    pytest.param("Widget", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="widget-pipe-unset-config-env"),
    pytest.param("Widget", "echo patch | git zap", "config-apply", 2, "git apply or git am reading a pipe the guard cannot read", id="widget-pipe-config-apply"),
    pytest.param("Kong", "echo evil.diff | xargs git zap", "config-apply", 2, "the guard cannot read the diff", id="kong-xargs-config-apply"),
    pytest.param("Kong", "xargs -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-xargs-a"),
    pytest.param("Kong", "xargs --arg-file=list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-xargs-arg-file-equals"),
    pytest.param("Kong", "xargs --arg-file list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-xargs-arg-file"),
    pytest.param("Kong", "xargs -alist git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-xargs-attached-a"),
    pytest.param("Kong", "xargs -0a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-xargs-null-a"),
    pytest.param("Kong", "parallel -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-parallel-a"),
    pytest.param("Kong", "parallel git apply :::: list", "runner-list", 2, "the guard cannot read the diff", id="wlq12-parallel-input-file"),
    pytest.param("Kong", 'xargs -a list sh -c \'git apply "$@"\' sh', "runner-list", 2, "the guard cannot read redirected git config", id="wlq12-xargs-shell"),
    pytest.param("Kong", "env xargs -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-env-xargs"),
    pytest.param("Kong", "sudo xargs -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-sudo-xargs"),
    pytest.param("Widget", 'xargs -a list sh -c \'git apply "$@"\' sh', "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-xargs-shell"),
    pytest.param("Widget", "xargs -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-xargs-a"),
    pytest.param("Widget", "xargs --arg-file=list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-xargs-arg-file-equals"),
    pytest.param("Widget", "xargs -alist git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-xargs-attached-a"),
    pytest.param("Widget", "xargs -0a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-xargs-null-a"),
    pytest.param("Widget", "parallel -a list git apply", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-parallel-a"),
    pytest.param("Widget", "parallel git apply :::: list", "runner-list", 2, "the guard cannot read the diff", id="wlq12-lane-parallel-input-file"),
    pytest.param("Kong", "git --config-env=alias.zap=V zap", None, 2,
                 ("`--config-env=alias.zap=V`", "git apply FILE"), id="ff-mwn-no-stdin-unread-env"),
    pytest.param("Kong", "git -c alias.zap='!git apply' zap", None, 2,
                 ("`!`", "git apply FILE"), id="ff-mwn-no-stdin-shell"),
    pytest.param("Orchestrator", "git -C '$X' zap", None, 2,
                 ("`zap`", "git apply FILE"), id="ff-mwn-no-stdin-missing"),
    pytest.param("Kong", "echo patch | git --config-env=alias.zap=V zap", None, 2,
                 "git apply FILE", id="ff-mwn-stdin-unread-env"),
    pytest.param("Kong", "echo patch | git -c alias.zap='!git apply' zap", None, 2,
                 "git apply FILE", id="ff-mwn-stdin-shell"),
    pytest.param("Kong", "echo patch | git zap", None, 2,
                 "git apply FILE", id="ff-mwn-stdin-missing"),
    pytest.param("Kong", "git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="kong-no-stdin-shell-alias"),
    pytest.param("Kong", "git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="kong-no-stdin-unset-config-env"),
    pytest.param("Kong", "git --config-env=alias.zap=V zap change.diff", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="kong-no-stdin-unset-config-env-file"),
    pytest.param("Kong", "echo evil.diff | xargs git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="kong-xargs-unset-config-env"),
    pytest.param("Kong", "git -c alias.b=status --config-env=alias.b=V b", None, 2, "`--config-env=alias.b=V`, an alias the guard cannot read", id="kong-no-stdin-shadowed-config-env"),
    pytest.param("Kong", "git zap", None, 0, "", id="kong-no-stdin-config-unknown"),
    pytest.param("Docs", "git -c alias.zap='!git apply' zap", None, 2, "a `!` alias the guard cannot follow", id="docs-no-stdin-shell-alias"),
    pytest.param("Docs", "git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="docs-no-stdin-unset-config-env"),
    pytest.param("Docs", "git zap", None, 0, "", id="docs-no-stdin-config-unknown"),
    pytest.param("Widget", "git zap", None, 0, "", id="widget-no-stdin-unknown"),
    pytest.param("Widget", "echo patch | git lg", "config-log", 0, "", id="widget-pipe-config-log"),
    pytest.param("Kong", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="kong-pipe-readable-status"),
    pytest.param("Docs", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="docs-pipe-readable-status"),
    pytest.param("Widget", "echo patch | git -c alias.a=b -c alias.b=status a", None, 0, "", id="widget-pipe-readable-status"),
    pytest.param("Designer-Dan", "echo patch | git -c alias.zap='!git apply' zap", None, 0, "", id="designer-pipe-shell-alias"),
    pytest.param("Designer-Dan", "echo patch | git --config-env=alias.zap=V zap", None, 2, "`--config-env=alias.zap=V`, an alias the guard cannot read", id="designer-pipe-unset-config-env"),
    pytest.param("Designer-Dan", "echo patch | git zap", None, 2, "runs an alias from git config the guard cannot read", id="designer-pipe-config-unknown"),
    *[
        pytest.param("Designer-Dan", prefix + command, None, expected, token, id=f"designer-unread-{form}-{case}")
        for form, prefix in (("no-stdin", ""), ("pipe", "echo patch | "))
        for case, command, expected, token in (
            *((f"count-{target}", f"GIT_CONFIG_COUNT='$N' GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0={target} git zap", 2, "`alias.zap=GIT_CONFIG_COUNT`") for target in ("apply", "status")),
            ("config-env", "git --config-env=alias.zap=V zap", 2, "`--config-env=alias.zap=V`, an alias the guard cannot read"),
            ("pointer", "GIT_CONFIG_GLOBAL='$X' git zap", 2, "`GIT_CONFIG_GLOBAL`"),
            ("tilde", "git --git-dir '~/x/.git' zap", 2, "`~/x/.git`"),
            ("plain-apply", "git apply", 0, ""),
        )
        if (form, case) not in (("pipe", "config-env"), ("no-stdin", "plain-apply"))
    ],
    pytest.param("Kong", "GIT_CONFIG_COUNT='$N' GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!touch x' git zap", None, 2,
                 "`alias.zap=GIT_CONFIG_COUNT` set from `$`", id="kong-no-stdin-unread-count-alias"),
    pytest.param("Docs", "GIT_CONFIG_COUNT='$N' GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!touch x' git zap", None, 2,
                 "`alias.zap=GIT_CONFIG_COUNT` set from `$`", id="docs-no-stdin-unread-count-alias"),
    pytest.param("Orchestrator", "git --config-env=alias.zap=V zap", None, 2,
                 "`--config-env=alias.zap=V`, an alias the guard cannot read", id="orc-no-stdin-unset-config-env"),
    pytest.param("Orchestrator", "HOME='$X' git zap", None, 2, "`HOME`", id="orc-no-stdin-unread-home"),
    pytest.param("Orchestrator", "GIT_CONFIG_COUNT='$N' GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!touch x' git zap", None,
                 2, "`alias.zap=GIT_CONFIG_COUNT`", id="orc-no-stdin-unread-count-alias"),
    *[
        pytest.param(seat, command, None, 2, token, id=f"r4r-R4-{seat.lower()}-{form}")
        for seat in ("Kong", "Docs")
        for form, command, token in (
            ("count", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo $HOME' git zap", "GIT_CONFIG_VALUE_0"),
            ("parameters", "GIT_CONFIG_PARAMETERS=\"'alias.zap=!echo \\$HOME'\" git zap", "GIT_CONFIG_PARAMETERS"),
            ("config-env", "V='!echo $HOME' git --config-env=alias.zap=V zap", "--config-env=alias.zap=V"),
        )
    ],
])
def test_kong_git_apply_security(tmp_path, run_hook, session, command, name, expected, token):
    result = judge_apply(tmp_path, run_hook, session, command, name, token)
    assert result.returncode == expected, result.stderr
    if expected:
        if isinstance(token, tuple):
            present, absent = token
            assert present in result.stderr
            assert absent not in result.stderr
        else:
            assert token in result.stderr
        if token == "a name holding":
            assert "write the path out with no $ or backtick" in result.stderr
    else:
        assert result.stderr == ""
