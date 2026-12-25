# codechi:test zut
import shlex

import pytest

from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs

ROLES = [
    ("change-reviewer", 'read_only_git = ["test-scout"]'),
    ("spec-guard-check", 'read_only_git = ["test-scout"]'),
    ("preflight-checker", 'read_only_git = ["test-scout"]'),
    ("root-cause-investigator", 'read_only_git = ["test-scout"]'),
    ("test-scout", 'read_only_git = ["change-reviewer"]'),
    ("security-reviewer", 'read_only_git = ["test-scout"]'),
]

FORMS = [
        ("checkout", "git checkout main", "`git checkout` is not a read"),
        ("detach", "git checkout --detach", "`git checkout` is not a read"),
        ("detach-revision", "git checkout --detach HEAD~1", "`git checkout` is not a read"),
        ("switch", "git switch --detach main", "`git switch` is not a read"),
        ("git-c", "git -C /some/dir checkout main", "`git checkout` is not a read"),
        ("env", "env git checkout main", "`git checkout` is not a read"),
        ("shell", 'sh -c "git checkout main"', "`git checkout` is not a read"),
        ("xargs", "echo main | xargs git checkout", "`git checkout` is not a read"),
        ("branch", "git branch", "`git branch` is not a read"),
        ("stash", "git stash", "`git stash` is not a read"),
        ("reset", "git reset --hard", "`git reset` is not a read"),
        ("unknown", "git frobnicate", "`git frobnicate` is not a read"),
        ("status", "git status", ""),
        ("log", "git log --oneline -3", ""),
        ("diff", "git diff HEAD~1", ""),
        ("git-c-log", "git -C /some/dir log", ""),
        ("show", "git --no-pager show HEAD", ""),
        ("grep", "git grep foo", ""),
        ("indicator", "git log --output-indicator-new=+", ""),
        ("path-after-separator", "git log -- --output", ""),
        ("sed-dollar", "sed -n '1,$p' file", ""),
        ("blame", "git blame file", ""),
        ("rev-parse", "git rev-parse HEAD", ""),
        ("ls-files", "git ls-files", ""),
        ("ls-tree", "git ls-tree HEAD", ""),
        ("cat-file", "git cat-file -t HEAD", ""),
        ("describe", "git describe", ""),
        ("rev-list", "git rev-list HEAD", ""),
        ("shortlog", "git shortlog", ""),
        ("merge-base", "git merge-base HEAD main", ""),
        ("show-ref", "git show-ref", ""),
        ("for-each-ref", "git for-each-ref", ""),
        ("git-dir", "git --git-dir /some/dir status", ""),
        ("work-tree", "git --work-tree /some/dir status", ""),
        ("diff-output", "git diff --output=/tmp/x", "`git diff` with `--output` can write a file or run a program"),
        ("show-output", "git show --output /tmp/x HEAD", "`git show` with `--output` can write a file or run a program"),
        ("abbreviated-output", "git log --outp=/tmp/x", "`git log` with `--output` can write a file or run a program"),
        ("config", "git -c core.pager=vim log", "`git log` with `-c core.pager` can write a file or run a program"),
        ("config-plain-pager", "git -c core.pager=cat log", ""),
        ("config-ordinary", "git -c color.ui=never log", ""),
        ("config-fsmonitor", "git -c core.fsmonitor=x status", "`git status` with `-c core.fsmonitor` can write a file or run a program"),
        ("config-textconv", "git -c diff.bin.textconv=x show HEAD", "`git show` with `-c diff.bin.textconv` can write a file or run a program"),
        ("config-alias", "git -c alias.st=x status", "`git status` with `-c alias.st` can write a file or run a program"),
        ("config-include-if", "git -c includeIf.gitdir:/x.path=/y log", "`git log` with `-c includeIf.gitdir:/x.path` can write a file or run a program"),
        ("config-env", "git --config-env core.pager=P log", "`git log` with `--config-env core.pager` can write a file or run a program"),
        ("config-env-ordinary", "git --config-env color.ui=C log", ""),
        ("config-env-equals", "git --config-env=core.pager=P status", "`git status` with `--config-env core.pager` can write a file or run a program"),
        ("pager-short", "git grep -O foo", "`git grep` with `-O` can write a file or run a program"),
        ("pager-short-value", "git grep -Ovim foo", "`git grep` with `-O` can write a file or run a program"),
        ("pager-cluster", "git grep -nO foo", "`git grep` with `-O` can write a file or run a program"),
        ("pager-long", "git grep --open-files-in-pager=vim foo", "`git grep` with `--open-files-in-pager` can write a file or run a program"),
        ("pager-abbreviated", "git grep --open-files foo", "`git grep` with `--open-files-in-pager` can write a file or run a program"),
        ("parallel-variable", "parallel $G checkout --detach ::: main", "`git checkout` is not a read"),
        ("parallel-glob", "parallel 'g?t' checkout ::: main", "`git checkout` is not a read"),
        ("parallel-git", "parallel git checkout --detach ::: main", "`git checkout` is not a read"),
        ("find-exec", r"find . -exec git checkout {} \;", "`git checkout` is not a read"),
        ("dashed-checkout", "/opt/git/libexec/git-core/git-checkout --detach", "`git checkout` is not a read"),
        ("dashed-switch", "git-switch main", "`git switch` is not a read"),
        ("dashed-log", "git-log -3", ""),
        ("git-dir-env", "GIT_DIR=/some/dir git status", ""),
        ("exec-path-print", "git --exec-path", ""),
        ("locale-env", "LC_ALL=C git log", ""),
        ("git-pager-env", "GIT_PAGER=vim git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("git-pager-plain", "GIT_PAGER=less git log", ""),
        ("git-pager-empty", "GIT_PAGER= git log", ""),
        ("pager-env", "PAGER=more git log", "`git log` with `PAGER` can write a file or run a program"),
        ("pager-plain", "PAGER=cat git log", ""),
        ("external-diff-env", "GIT_EXTERNAL_DIFF=x git diff", "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("config-count-env", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=x git status", "`git status` with `GIT_CONFIG_KEY_0` can write a file or run a program"),
        ("config-count-ordinary", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=color.ui GIT_CONFIG_VALUE_0=never git status", ""),
        ('config-parameters-env', 'GIT_CONFIG_PARAMETERS="\'core.pager\'=\'vim\'" git status', '`git status` with `GIT_CONFIG_PARAMETERS` can write a file or run a program'),
        ('config-parameters-ordinary', 'GIT_CONFIG_PARAMETERS="\'color.ui\'=\'never\'" git status', ''),
        ("trace-env", "GIT_TRACE=/tmp/t git status", "`git status` with `GIT_TRACE` can write a file or run a program"),
        ("trace-plain", "GIT_TRACE=1 git status", ""),
        ("config-file-env", "GIT_CONFIG_GLOBAL=/tmp/c git log", "`git log` with `GIT_CONFIG_GLOBAL` can write a file or run a program"),
        ("ssh-command-env", "GIT_SSH_COMMAND=x git log", "`git log` with `GIT_SSH_COMMAND` can write a file or run a program"),
        ("index-file-env", "GIT_INDEX_FILE=/tmp/i git status", "`git status` with `GIT_INDEX_FILE` can write a file or run a program"),
        ("export-earlier", "export GIT_EXTERNAL_DIFF=x; git diff", "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("assign-earlier", "GIT_PAGER=vim; export GIT_PAGER; git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("export-double-quoted", 'export "GIT_PAGER=vim"; git log', "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("export-single-quoted", "export 'GIT_EXTERNAL_DIFF=x'; git diff", "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("export-backslash", 'export \\GIT_PAGER=x; git log', "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("export-split-name", 'export GIT_EXT""ERNAL_DIFF=x; git diff', "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("shell-export", "sh -c 'export GIT_EXTERNAL_DIFF=x; git diff'", "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("shell-export-five-deep", "sh -c " + shlex.quote("sh -c " + shlex.quote("sh -c " + shlex.quote(
            "sh -c " + shlex.quote("sh -c 'export GIT_EXTERNAL_DIFF=x'")))) + "; git diff",
         "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("shell-export-five-deep-harmless", "sh -c " + shlex.quote("sh -c " + shlex.quote("sh -c " + shlex.quote(
            "sh -c " + shlex.quote("sh -c 'export FOO=x'")))) + "; git diff", ""),
        ("shell-export-four-deep", "sh -c " + shlex.quote("sh -c " + shlex.quote(
            "sh -c " + shlex.quote("sh -c 'export GIT_EXTERNAL_DIFF=x'"))) + "; git diff",
         "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("bash-export", "bash -c 'export GIT_PAGER=vim; git log'", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("shell-export-double-quoted", 'sh -c \'export "GIT_EXTERNAL_DIFF=x"; git diff\'', "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("shell-export-escaped-quotes", 'sh -c "export \\"GIT_PAGER=vim\\"; git log"', "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("shell-export-split-name", 'sh -c \'export GIT_EXT""ERNAL_DIFF=x; git diff\'', "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("shell-export-backslash", "sh -c 'export \\GIT_PAGER=x; git log'", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("earlier-segment", "echo done; git log", ""),
        ('config-filter-clean', 'git -c filter.lfs.clean=x status', '`git status` with `-c filter.lfs.clean` can write a file or run a program'),
        ('config-filter-smudge', 'git -c filter.lfs.smudge=x diff', '`git diff` with `-c filter.lfs.smudge` can write a file or run a program'),
        ('config-filter-process', 'git -c filter.lfs.process=x status', '`git status` with `-c filter.lfs.process` can write a file or run a program'),
        ('config-filter-required', 'git -c filter.lfs.required=true status', ''),
        ('config-env-filter-clean', 'git --config-env filter.lfs.clean=F status', '`git status` with `--config-env filter.lfs.clean` can write a file or run a program'),
        ('parameters-filter-smudge', 'GIT_CONFIG_PARAMETERS="\'filter.lfs.smudge\'=\'x\'" git diff', '`git diff` with `GIT_CONFIG_PARAMETERS` can write a file or run a program'),
        ('parameters-filter-required', 'GIT_CONFIG_PARAMETERS="\'filter.lfs.required\'=\'true\'" git diff', ''),
        ('config-key-filter-process', 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=filter.lfs.process GIT_CONFIG_VALUE_0=x git status', '`git status` with `GIT_CONFIG_KEY_0` can write a file or run a program'),
        ('config-key-filter-required', 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=filter.lfs.required GIT_CONFIG_VALUE_0=true git status', ''),
        ('nice-shell', "nice -n 5 sh -c 'export GIT_EXTERNAL_DIFF=x; git diff'", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('timeout-shell', "timeout 5 bash -c 'export GIT_PAGER=vim; git log'", '`git log` with `GIT_PAGER` can write a file or run a program'),
        ('sudo-shell', "sudo sh -c 'export GIT_EXTERNAL_DIFF=x; git diff'", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('env-option-shell', "env -u HOME bash -c 'export GIT_PAGER=vim; git log'", '`git log` with `GIT_PAGER` can write a file or run a program'),
        ('stdbuf-shell', "stdbuf -oL sh -c 'export GIT_EXTERNAL_DIFF=x; git diff'", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('caffeinate-shell', "caffeinate -i sh -c 'export GIT_EXTERNAL_DIFF=x; git diff'", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('timeout-echo-control', "timeout 5 echo sh -c 'export GIT_PAGER=vim'; git log", ''),
        ("shell-as-argument", "git log sh -c 'export GIT_PAGER=vim'", ""),
        ("builtin-export", "builtin export GIT_PAGER=vim; git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ('config-include-path', 'git -c include.path=/tmp/c log', '`git log` with `-c include.path` can write a file or run a program'),
        ('config-diff-command', 'git -c diff.bin.command=x diff', '`git diff` with `-c diff.bin.command` can write a file or run a program'),
        ('config-file-env-plain', 'GIT_CONFIG=/tmp/c git log', '`git log` with `GIT_CONFIG` can write a file or run a program'),
        ('config-system-env', 'GIT_CONFIG_SYSTEM=/tmp/c git log', '`git log` with `GIT_CONFIG_SYSTEM` can write a file or run a program'),
        ('shell-option-first', "bash -o pipefail -c 'export GIT_EXTERNAL_DIFF=x; git diff'", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('shell-long-option-first', "bash --norc -c 'export GIT_PAGER=vim; git log'", '`git log` with `GIT_PAGER` can write a file or run a program'),
        ('watch-export', "watch 'export GIT_PAGER=vim; git log'", '`git log` with `GIT_PAGER` can write a file or run a program'),
        ('parallel-export', "parallel 'export GIT_EXTERNAL_DIFF=x; git diff' ::: a", '`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program'),
        ('dashed-in-variable-folder', 'parallel $HOME/bin/git-checkout --detach ::: main', '`git checkout` is not a read'),
        ('dashed-variable-verb', 'parallel git-$V --detach ::: main', '`git $V` is not a read'),
        ("config-ssh-command", "git -c core.sshCommand=x log", "`git log` with `-c core.sshCommand` can write a file or run a program"),
        ("config-hooks-path", "git -c core.hooksPath=/tmp/h status", "`git status` with `-c core.hooksPath` can write a file or run a program"),
        ("config-diff-external", "git -c diff.external=x diff", "`git diff` with `-c diff.external` can write a file or run a program"),
        ("config-gpg-program", "git -c gpg.program=x log", "`git log` with `-c gpg.program` can write a file or run a program"),
        ("config-credential-helper", "git -c credential.helper=x log", "`git log` with `-c credential.helper` can write a file or run a program"),
        ("config-pager-log", "git -c pager.log=vim log", "`git log` with `-c pager.log` can write a file or run a program"),
        ("config-pager-log-plain", "git -c pager.log=less log", ""),
        ("exec-path-env", "GIT_EXEC_PATH=/tmp/x git log", "`git log` with `GIT_EXEC_PATH` can write a file or run a program"),
        ("ssh-env", "GIT_SSH=x git log", "`git log` with `GIT_SSH` can write a file or run a program"),
        ("askpass-env", "GIT_ASKPASS=x git log", "`git log` with `GIT_ASKPASS` can write a file or run a program"),
        ("export-after-name", "export FOO GIT_EXTERNAL_DIFF=x; git diff", "`git diff` with `GIT_EXTERNAL_DIFF` can write a file or run a program"),
        ("declare-after-name", "declare -x FOO GIT_PAGER=vim; git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ('quoted-export-text', "git log --grep 'export GIT_PAGER=x'", ''),
        ("parallel-dashed-variable", "parallel $V-checkout --detach ::: main", "`git checkout` is not a read"),
        ("sed-git-name", "sed -n '1,$p' config", ""),
        ("grep-assignment-text", "git log --grep 'GIT_PAGER=x'", ""),
        ("env-git-pager", "env GIT_PAGER=vim git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("exec-path-value", "git --exec-path=/tmp/x status", "`git status` with `--exec-path` can write a file or run a program"),
        ("env-order-git-pager", "GIT_PAGER=vim PAGER=more git log", "`git log` with `GIT_PAGER` can write a file or run a program"),
        ("env-order-pager", "PAGER=more GIT_PAGER=vim git log", "`git log` with `PAGER` can write a file or run a program"),
]

CASES = [
    pytest.param(role, setting, command, reason, False, "", "", role, id=f"{role}-{case}")
    for role, excluded in ROLES
    for case, setting, command, reason in [
        ("default-checkout", "", "git checkout --detach", "`git checkout` is not a read"),
        ("default-status", "", "git status", ""),
        ("excluded", excluded, "git checkout --detach", ""),
    ]
] + [
    pytest.param("change-reviewer", "", command, reason, False, "", "", "change-reviewer", id=case)
    for case, command, reason in FORMS
] + [
    pytest.param("change-reviewer", 'read_only_git = ["test-scout"]', command, "", False,
                 "", "", "change-reviewer", id=f"{case}-off")
    for case, command, reason in FORMS if reason
] + [
    pytest.param(role, setting, "git checkout main", reason, malformed, "", "", role, id=case)
    for case, role, setting, reason, malformed in [
        ("empty-list", "change-reviewer", "read_only_git = []", "", False),
        ("added-role", "request-lead", 'read_only_git = ["request-lead"]', "`git checkout` is not a read", False),
        ("malformed-string", "spec-guard-check", 'read_only_git = "change-reviewer"', "`git checkout` is not a read", True),
        ("malformed-elements", "spec-guard-check", "read_only_git = [1]", "`git checkout` is not a read", True),
        ("zone-guard-not-table", "change-reviewer", "zone_guard = 1", "`git checkout` is not a read", False),
        ("request-lead-unaffected", "request-lead", "", "", False),
        ("coder-unaffected", "port-coder-1", "", "", False),
        ("no-agent-type", "", "", "", False),
    ]
] + [
    pytest.param(role, "", "git checkout main", reason, False, agent_id, assistant, expected_role, id=case)
    for case, role, agent_id, assistant, expected_role, reason in [
        ("manifest-role", "", "", "Security-Reviewer", "security-reviewer", "`git checkout` is not a read"),
        ("subagent-role", "port-coder-1", "agent-1", "Security-Reviewer", "port-coder-1", ""),
        ("manifest-writable-role", "", "", "request-lead", "request-lead", ""),
    ]
]


@pytest.mark.parametrize("mode", ["lane", "packages", "orc"])
@pytest.mark.parametrize("role,setting,command,reason,malformed,agent_id,assistant,expected_role", CASES)
def test_read_only_git(tmp_path, mode, role, setting, command, reason, malformed, agent_id, assistant, expected_role):
    session = "orc" if mode == "orc" else "cli"
    env = dict(CODETEAM_MANIFEST=str(tmp_path / "team.toml"), CODETEAM_SESSION=session)
    if mode == "lane":
        env.update(CODETEAM_ZONE="cli", CODETEAM_SWT=str(tmp_path / "repo"))
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    manifest = f"{setting}\n" if setting == "zone_guard = 1" else f"[zone_guard]\n{setting}\n"
    if assistant:
        manifest += f'[[assistants]]\nname = "{session}"\nagent = "{assistant}"\n'
    ctx.ports.files.write_text(ctx.manifest, manifest)
    ctx.state.AGENT_TYPE = role
    ctx.state.AGENT_ID = agent_id
    if isinstance(reason, tuple):
        reason = reason[0 if mode == "lane" else 1]
    packages_only = mode == "packages"
    if not reason:
        assert check_command(ctx, command, ctx.cwd, packages_only=packages_only) is None
        return
    expected = (f"PKG:{expected_role} runs git read-only: {reason} (SPEC-branch-flow-v5.5 §8, "
                "the roles that never edit run git read-only; the setting is [zone_guard] read_only_git")
    if malformed:
        expected += "; [zone_guard] read_only_git is malformed (not a list of strings), so the default roles hold"
    with pytest.raises(Denied) as denied:
        check_command(ctx, command, ctx.cwd, packages_only=packages_only)
    assert str(denied.value) == expected + ")"


@pytest.mark.parametrize("role,command,refused", [
    pytest.param(role, command, refused and role != "request-lead", id=f"{role}-{case}")
    for role in ["change-reviewer", "spec-guard-check", "preflight-checker", "root-cause-investigator", "test-scout",
                 "security-reviewer", "request-lead"]
    for case, command, refused in [
        ("checkout", "echo $'a\\'b'; git checkout --detach", True),
        ("status", "echo $'a\\'b'; git status", True),
        ("split-git", "echo $'a\\'b'; g\"\"it checkout --detach", True),
        ("escaped-git", "echo $'a\\'b'; g\\it checkout --detach", True),
        ("variable-git", "echo $'a\\'b'; G=git; $G checkout --detach", True),
        ("no-git", "echo $'a\\'b'; ls", True),
    ]
])
def test_unreadable_line(tmp_path, role, command, refused):
    env = dict(CODETEAM_MANIFEST=str(tmp_path / "team.toml"), CODETEAM_SESSION="cli")
    ctx = Session(**hook_inputs(env, cwd=str(tmp_path)))
    ctx.ports.files.ensure_folder(tmp_path)
    ctx.ports.files.write_text(ctx.manifest, "")
    ctx.state.AGENT_TYPE = role
    if not refused:
        assert check_command(ctx, command, ctx.cwd, packages_only=True) is None
        return
    with pytest.raises(Denied) as denied:
        check_command(ctx, command, ctx.cwd, packages_only=True)
    assert str(denied.value) == (
        f"PKG:{role} runs git read-only: the guard cannot read this line (an unclosed quote, or a `$'...'` holding an "
        "escaped quote), so it "
        "cannot tell whether it runs git (SPEC-branch-flow-v5.5 §8, "
        "the roles that never edit run git read-only; the setting is [zone_guard] read_only_git)")
