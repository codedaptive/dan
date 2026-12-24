# codechi:test zit
from dan.paths.env_name import env_name
import json
import shlex
from pathlib import Path

import pytest

from dan.adapters.files import LocalFiles
from dan.hooks.session import Session
from dan.hooks.zone_guard.check_command import check_command
from dan.hooks.zone_guard.decide import decide
from dan.model.errors import Denied
from dan.testing.hooks import hook_inputs


REMOTE = "ssh host sh -s < script.sh"


def _seat(tmp_path, seat, real_files=False, home=None):
    swt = tmp_path / "team-x" / "workcrews" / "Widget" / "repo"
    manifest = tmp_path / "team.toml"
    lanes = {"zoned", "walled", "orc-only", "packages-lane"}
    names = {"orc": "orc", "kong": "Kong-X", "designer": "Designer-X", "docs": "Docs-X",
             "docs-review": "DocsReview-X", "nagatha": "Nagatha-X"}
    env = {env_name('CODETEAM_MANIFEST'): str(manifest), env_name('CODETEAM_SESSION'): names.get(seat, "Widget")}
    if home is not None:
        env["HOME"] = str(home)
    if seat in lanes:
        env.update(**{env_name('CODETEAM_SWT'): str(swt)}, **{env_name('CODETEAM_ZONE'): "hooks" if seat == "zoned" else "."})
    cwd = swt if seat in lanes else tmp_path
    ctx = Session(**hook_inputs(env, cwd=str(cwd)))
    if real_files:
        ctx.ports.files = LocalFiles()
    files = ctx.ports.files
    files.ensure_folder(cwd)
    text = 'orchestrator_owns = ["teams"]\n' if seat == "orc-only" else ""
    text += '[[lanes]]\nname = "Widget"\npath = "."\n'
    text += '[[assistants]]\nname = "Kong-X"\nagent = "spec-guard"\n'
    text += '[[assistants]]\nname = "Designer-X"\nrole = "designer"\n'
    text += '[[assistants]]\nname = "Docs-X"\nagent = "docs"\n'
    text += '[[assistants]]\nname = "DocsReview-X"\nagent = "docs-review"\n'
    text += '[[assistants]]\nname = "Nagatha-X"\nagent = "integration-builder"\n'
    files.write_text(manifest, text)
    if seat in lanes:
        team_json = tmp_path / "team-x" / "team" / "team.json"
        files.ensure_folder(team_json.parent)
        lane_data = {"Widget": {"path": "hooks" if seat == "zoned" else "."}}
        if seat == "walled":
            lane_data["Other"] = {"path": "other"}
        files.write_text(team_json, json.dumps({"lanes": lane_data}))
    return ctx, str(cwd), seat in {"packages-lane", "kong", "designer", "docs", "docs-review", "nagatha"}


def _check_config_write(setup, command, refused):
    ctx, cwd, packages_only = setup
    ctx.ports.files.write_text(Path(cwd) / "script.sh", "true\n")
    try:
        if packages_only:
            check_command(ctx, command, cwd, packages_only=True)
        else:
            ctx.check_command(ctx, command, cwd)
        refusal = None
    except Denied as error:
        refusal = str(error)
    if refused:
        assert refusal is not None
        if "a shell reading its commands from stdin" in refusal:
            assert "git config write outside the clone" not in refusal
            assert REMOTE in refusal
        else:
            assert (refused if isinstance(refused, str) else "git config write outside the clone") in refusal
    else:
        assert refusal is None


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("kong", 'env -C~/z env -C "~/y" ls $(echo x)', False,
                 id="sec-tilde-kong-chained-quoted-substitution"),
    pytest.param("docs", 'env -C~/z env -C "~/y" ls $(echo x)', False,
                 id="sec-tilde-docs-chained-quoted-substitution"),
    pytest.param("orc", 'env -C~/z env -C "~/y" ls $(echo x)', False,
                 id="sec-tilde-orc-chained-quoted-substitution"),
    pytest.param("zoned", 'env -C~/z env -C "~/y" frob $(echo x)', "the folder `~/y`",
                 id="sec-tilde-zoned-chained-quoted-substitution"),
    pytest.param("kong", "env -C ~+ ls $(echo x)", False, id="sec-tilde-kong-env-c-plus-substitution"),
    pytest.param("docs", "env -C ~+ ls $(echo x)", False, id="sec-tilde-docs-env-c-plus-substitution"),
    pytest.param("orc", "env -C ~+ ls $(echo x)", False, id="sec-tilde-orc-env-c-plus-substitution"),
    pytest.param("zoned", "env -C ~+ frob $(echo x)", "the folder `~+`", id="sec-tilde-zoned-env-c-plus-substitution"),
    pytest.param("kong", "env -C ~/z env -C y ls $(echo x)", False, id="sec-tilde-kong-chained-plain-substitution"),
    *[
        pytest.param(seat, command, False, id=f"{seat}-say-data-{form}")
        for seat in ("zoned", "kong", "orc")
        for form, command in (
            ("codeteam", 'codeteam say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("quoted-semicolon", 'codeteam say t.toml loop loop NOTE Orc "x (y; z) is ready?"'),
            ("codeteam2", 'codeteam2 say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("ccdan", 'ccdan say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
            ("path-codeteam", 'design/dan/bin/codeteam say t.toml general runtime REQUEST Orc-Dan2x "ff-nnxrqvys-sev3 (runtime sev 3 fixes nnxrqvys 1 and 2) is ready ... GO for a Tao turn?"'),
        )
    ],
    *[
        pytest.param(seat, f'codeteam say t.toml loop loop NOTE Orc "{text}"', False,
                     id=f"{seat}-say-punct-{name}")
        for seat in ("zoned", "kong", "orc")
        for name, text in (
            ("open-paren", "a ( b c"),
            ("close-paren", "a ) b c"),
            ("semicolon", "a ; b c"),
            ("question", "a ? b c"),
            ("open-bracket", "a [ b c"),
            ("close-bracket", "a ] b c"),
            ("star", "a * b c"),
            ("ampersand", "a & b c"),
            ("pipe", "a | b c"),
            ("newline", "a\nb c"),
        )
    ],
    *[
        pytest.param(seat, command, True, id=f"{seat}-say-exec-{form}")
        for seat in ("zoned", "kong", "orc")
        for form, command in (
            ("substitution", 'codeteam say t.toml loop loop NOTE Orc "$(git config --global x.y z)"'),
            ("backtick", 'codeteam say t.toml loop loop NOTE Orc "`git config --global x.y z`"'),
            ("semicolon", 'codeteam say t.toml loop loop NOTE Orc "x"; git config --global x.y z'),
            ("and", 'codeteam say t.toml loop loop NOTE Orc "x" && git config --global x.y z'),
            ("newline", 'codeteam say t.toml loop loop NOTE Orc "x"\ngit config --global x.y z'),
        )
    ],
    pytest.param("zoned", "git -C /etc apply up.diff", "git-route", id="route-apply-unreadable"),
    pytest.param("zoned", 'sometool "git apply up.diff"', "git-route", id="route-unlisted-runner"),
    pytest.param("zoned", 'echo x | sometool "git apply up.diff"', "git-route", id="route-piped-runner"),
    pytest.param("zoned", "git apply {patch}", "lane-route", id="route-readable-outside-zone"),
    *[
        pytest.param(seat, command, "`!` alias", id=f"r4-1-{seat}-{form}")
        for seat in ("kong", "docs", "docs-review")
        for form, command in (
            ("env-count-shell-alias", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo hi' git zap"),
            ("env-parameters-shell-alias", 'GIT_CONFIG_PARAMETERS="\'alias.zap=!echo hi\'" git zap'),
        )
    ],
    *[
        pytest.param(seat, f'{variable}=/tmp/x git status', variable, id=f"r4-4-{seat}-{variable.lower()}")
        for seat in ("kong", "docs")
        for variable in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")
    ],
    *[
        pytest.param(seat, f'export {variable}=/tmp/x; git status', variable,
                     id=f"r4-4-{seat}-export-{variable.lower()}")
        for seat in ("kong", "docs")
        for variable in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")
    ],
    *[
        pytest.param(seat, f"GIT_CONFIG_COUNT='{count}' GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status",
                     "include.path", id=f"r4-5-{seat}-{name}")
        for seat in ("kong", "docs")
        for name, count in (("space", " 1"), ("plus", "+1"))
    ],
    pytest.param("kong", "export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f; git status",
                 "include.path", id="r4-2-kong-export-include"),
    pytest.param("zoned", "git config --global x.y z", "git config --local KEY VALUE", id="zoned-write"),
    pytest.param("zoned", "git config --global --get user.name", False, id="zoned-read"),
    pytest.param("walled", "git config --global x.y z", True, id="walled-write"),
    pytest.param("walled", "git config --global --get user.name", False, id="walled-read"),
    pytest.param("orc-only", "git config --global x.y z", True, id="orc-only-write"),
    pytest.param("orc-only", "git config --global --get user.name", False, id="orc-only-read"),
    pytest.param("packages-lane", "git config --global x.y z", True, id="packages-lane-write"),
    pytest.param("packages-lane", "git config --global --get user.name", False, id="packages-lane-read"),
    pytest.param("orc", "git config --global x.y z", True, id="orc-write"),
    pytest.param("orc", "git config --global --get user.name", False, id="orc-read"),
    pytest.param("kong", "git config --global x.y z", True, id="kong-write"),
    pytest.param("kong", "git config --global --get user.name", False, id="kong-read"),
    pytest.param("designer", "git config --global x.y z", True, id="designer-write"),
    pytest.param("designer", "git config --global --get user.name", False, id="designer-read"),
    pytest.param("docs", "git config --global x.y z", True, id="docs-write"),
    pytest.param("docs", "git config --global --get user.name", False, id="docs-read"),
    pytest.param("orc", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="orc-env"),
    pytest.param("kong", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="kong-env"),
    pytest.param("designer", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="designer-env"),
    pytest.param("docs", "GIT_CONFIG_GLOBAL=/tmp/g git config x.y z", True, id="docs-env"),
    pytest.param("orc", "parallel git config --global x.y z ::: a", True, id="orc-parallel-config"),
    pytest.param("orc", "awk 'BEGIN{system(\"git config --global x.y z\")}'", True, id="orc-awk-config"),
    pytest.param("orc", "parallel git branch -D zone/x ::: a", False, id="orc-parallel-branch"),
    pytest.param("kong", "parallel git config --global x.y z ::: a", True, id="kong-parallel-config"),
    pytest.param("orc", "parallel 'git config --global x.y z\necho \"' ::: a", "could not read this command line",
                 id="orc-parallel-unclosed"),
    pytest.param("kong", "parallel 'git config --global x.y z\necho \"' ::: a", True, id="kong-parallel-unclosed"),
    pytest.param("orc", "awk 'BEGIN{c=\"git config --global x.y z\"; system(c)}'", True, id="orc-awk-variable"),
    pytest.param("kong", "awk 'BEGIN{c=\"git config --global x.y z\"; system(c)}'", True, id="kong-awk-variable"),
    pytest.param("packages-lane", "awk 'BEGIN{c=\"git config --global x.y z\"; system(c)}'", True, id="packages-awk-variable"),
    pytest.param("orc", "awk 'BEGIN{system(\"g\" \"it config --global x.y z\")}'", True, id="orc-awk-concat"),
    pytest.param("kong", "awk 'BEGIN{system(\"g\" \"it config --global x.y z\")}'", True, id="kong-awk-concat"),
    pytest.param("orc", "awk 'BEGIN{system(\"\\147it config --global x.y z\")}'", True, id="orc-awk-octal"),
    pytest.param("kong", "awk 'BEGIN{system(\"\\147it config --global x.y z\")}'", True, id="kong-awk-octal"),
    pytest.param("orc", "awk 'BEGIN{c=\"git config --global x.y z\"; c | getline}'", True, id="orc-awk-getline"),
    pytest.param("kong", "awk 'BEGIN{c=\"git config --global x.y z\"; c | getline}'", True, id="kong-awk-getline"),
    pytest.param("orc", "awk 'BEGIN{system(\"echo hi\")}'", False, id="orc-awk-literal-control"),
    pytest.param("orc", r"\git config --global x.y z", True, id="orc-escaped-git"),
    pytest.param("kong", r"\git config --global x.y z", True, id="kong-escaped-git"),
    pytest.param("orc", "G=git; $G config --global x.y z", True, id="orc-variable-command"),
    pytest.param("kong", "G=git; $G config --global x.y z", True, id="kong-variable-command"),
    pytest.param("packages-lane", "G=git; $G config --global x.y z", True, id="packages-variable-command"),
    pytest.param("orc", "$(which git) config --global x.y z", True, id="orc-substitution-command"),
    pytest.param("kong", "$(which git) config --global x.y z", True, id="kong-substitution-command"),
    pytest.param("orc", "parallel '$G config --global x.y z' ::: a", True, id="orc-parallel-variable"),
    pytest.param("kong", "parallel '$G config --global x.y z' ::: a", True, id="kong-parallel-variable"),
    pytest.param("orc", "G=git; $G config --global --get user.name", False, id="orc-variable-read-control"),
    pytest.param("orc", "parallel 'sh -c \"git config --global x.y z\"' ::: a", True, id="orc-parallel-nested-shell"),
    pytest.param("orc", "echo 'git config --global x.y z' | sh", REMOTE, id="orc-pipe-sh"),
    pytest.param("kong", "echo 'git config --global x.y z' | sh", REMOTE, id="kong-pipe-sh"),
    pytest.param("packages-lane", "echo 'git config --global x.y z' | sh", True, id="packages-pipe-sh"),
    pytest.param("orc", "echo 'git config --global x.y z' | bash -s", REMOTE, id="orc-pipe-bash-stdin"),
    pytest.param("kong", "echo 'git config --global x.y z' | bash -s", REMOTE, id="kong-pipe-bash-stdin"),
    pytest.param("packages-lane", "echo 'git config --global x.y z' | bash -s", True, id="packages-pipe-bash-stdin"),
    pytest.param("orc", "awk 'BEGIN{print \"git config --global x.y z\" | \"sh\"}'", True, id="orc-awk-pipe-sh"),
    pytest.param("kong", "awk 'BEGIN{print \"git config --global x.y z\" | \"sh\"}'", True, id="kong-awk-pipe-sh"),
    pytest.param("packages-lane", "awk 'BEGIN{print \"git config --global x.y z\" | \"sh\"}'", True, id="packages-awk-pipe-sh"),
    pytest.param("orc", "sh -c 'git status'", False, id="orc-sh-command"),
    pytest.param("kong", "sh -c 'git status'", False, id="kong-sh-command"),
    pytest.param("orc", "bash script.sh", False, id="orc-bash-script"),
    pytest.param("kong", "bash script.sh", False, id="kong-bash-script"),
    pytest.param("orc", "parallel sh ::: x", False, id="orc-parallel-sh"),
    pytest.param("kong", "parallel sh ::: x", False, id="kong-parallel-sh"),
    pytest.param("zoned", "echo 'git config --global x.y z' | sh", REMOTE, id="zoned-pipe-sh"),
    pytest.param("orc", "echo 'git config --global x.y z' | busybox sh -s", True, id="orc-pipe-busybox-sh"),
    pytest.param("kong", "echo 'git config --global x.y z' | busybox sh -s", True, id="kong-pipe-busybox-sh"),
    pytest.param("orc", "echo 'git config --global x.y z' | $SHELL", True, id="orc-pipe-shell-variable"),
    pytest.param("kong", "echo 'git config --global x.y z' | $SHELL", True, id="kong-pipe-shell-variable"),
    pytest.param("orc", "echo 'git config --global x.y z' | \"$SHELL\" -s", True, id="orc-pipe-quoted-shell-stdin"),
    pytest.param("kong", "echo 'git config --global x.y z' | \"$SHELL\" -s", True, id="kong-pipe-quoted-shell-stdin"),
    pytest.param("orc", "awk 'BEGIN{print \"git config --global x.y z\" | \"$SHELL\"}'", True, id="orc-awk-pipe-shell-variable"),
    pytest.param("kong", "awk 'BEGIN{print \"git config --global x.y z\" | \"$SHELL\"}'", True, id="kong-awk-pipe-shell-variable"),
    pytest.param("orc", "echo 'git config --global x.y z' | parallel --pipe sh -s", True, id="orc-pipe-parallel-sh-stdin"),
    pytest.param("orc", 'echo x | parallel --pipe "env \'A=1 2\' sh" -s', REMOTE,
                 id="orc-parallel-quoted-env-stdin"),
    pytest.param("orc", 'echo x | parallel --pipe "env \'A=1 2\' cat" -s', False,
                 id="orc-parallel-quoted-env-cat-control"),
    pytest.param("orc", "echo x | sudo sh x.sh", False, id="orc-fed-sudo-script"),
    pytest.param("orc", "echo x | sudo flock f true", False, id="orc-fed-sudo-flock"),
    pytest.param("zoned", "echo x | sudo sh x.sh", False, id="zoned-fed-sudo-script"),
    pytest.param("zoned", "echo x | sudo flock f true", False, id="zoned-fed-sudo-flock"),
    pytest.param("orc", "parallel 'echo git config --global x.y z | sh; true' ::: a", True, id="orc-parallel-nested-pipe-sh"),
    pytest.param("orc", "parallel --pipe sh ::: x", False, id="orc-parallel-pipe-sh"),
    pytest.param("kong", "parallel --pipe sh ::: x", False, id="kong-parallel-pipe-sh"),
    pytest.param("zoned", "parallel --pipe sh ::: x", False, id="zoned-parallel-pipe-sh"),
    pytest.param("zoned", "parallel sh ::: x", False, id="zoned-parallel-sh"),
    pytest.param("zoned", 'pgrep -fl "cctao check.*share/claude-hooks"', False, id="zoned-pgrep-pattern"),
    pytest.param("zoned", 'pgrep "cctao a*"', False, id="zoned-pgrep-glob-pattern"),
    pytest.param("zoned", "parallel 'foo g*' ::: branch", "git `$RUNNER_INPUT`", id="zoned-refeed-glob-refused"),
    pytest.param("zoned", "parallel '{} -D' ::: 'git branch zone/x'", "command word `$RUNNER_INPUT`",
                 id="zoned-refeed-placeholder-program-refused"),
    pytest.param("zoned", "git $SUB branch", "git `$SUB`", id="zoned-rewritten-subcommand-refused"),
    pytest.param("zoned", 'codeteam say t.toml loop loop REQUEST Orc "is it done?"', False,
                 id="zoned-say-question-data"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", True, id=f"{seat}-fed-{n}")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
        for n, form in enumerate((
            "sudo -s", "sudo -i", "doas -s", "sudo -s --", "env sudo -s",
            "env -S 'sudo -s'", "env -S 'sudo -i'",
        ), 1)
    ],
    *[
        pytest.param(seat, "sudo -s <<< 'git config --global x.y z'", True, id=f"{seat}-here-string")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
    ],
    *[
        pytest.param(seat, form, False, id=f"{seat}-stdin-control-{n}")
        for seat in ("orc", "kong")
        for n, form in enumerate((
            "xargs -I{} echo {}", "env -S 'git status'", "xargs sh -c 'git status'",
            "xargs -I{} sudo -s", "sudo -s",
        ), 1)
    ],
    *[
        pytest.param(seat, "echo x | xargs -I{} sudo -s", False, id=f"{seat}-xargs-stdin-dev-null-sudo")
        for seat in ("orc", "kong", "zoned")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", token,
                     id=f"{seat}-xargs-stdin-{name}")
        for seat, token in (("orc", True), ("kong", True), ("zoned", REMOTE))
        for name, form in (
            ("open-tty-short", "xargs -o sh -s"),
            ("open-tty-long", "xargs --open-tty sh -s"),
            ("open-tty-combined", "xargs -oI{} sh -s"),
            ("plain", "xargs sh -s"),
            ("unknown-option", "xargs --frob sh -s"),
        )
        if (seat, name) != ("zoned", "unknown-option")
    ],
    pytest.param("zoned", "echo 'git config --global x.y z' | xargs --frob sh -s", "command word `$RUNNER_COMMAND`",
                 id="zoned-xargs-stdin-unknown-option"),
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", True, id=f"{seat}-stdin-pin-{n}")
        for seat in ("orc", "kong", "packages-lane")
        for n, form in enumerate(("env -S 'sh'", "xargs -I{} sh -c '{}'"), 1)
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe {form} -s", True,
                     id=f"{seat}-parallel-pipe-{form}")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
        for form in ("sudo", "doas")
    ],
    *[
        pytest.param(seat, "S=sudo; echo 'git config --global x.y z' | $S -s", True,
                     id=f"{seat}-variable-sudo-stdin")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"{seat}-one-rule-pipe-{name}")
        for seat in ("zoned", "walled")
        for name, form in (
            ("sudo-s", "sudo -s"), ("sudo-i", "sudo -i"), ("doas-s", "doas -s"),
            ("env-sudo", "env -S 'sudo -s'"), ("parallel-sudo", "parallel --pipe sudo -s"),
            ("busybox", "busybox sh -s"), ("ssh", "ssh host sh -s"),
        )
    ],
    *[
        pytest.param(seat, f"{form} < script.sh", True, id=f"{seat}-one-rule-file-{name}")
        for seat in ("zoned", "walled")
        for name, form in (("sudo", "sudo -s"), ("busybox", "busybox sh -s"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-one-rule-remote-{name}")
        for seat in ("zoned", "walled", "orc", "kong", "designer", "docs", "packages-lane")
        for name, command in (("file", REMOTE), ("cat", "cat script.sh | ssh host sh -s"))
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | ssh host sh -s", REMOTE,
                     id=f"{seat}-one-rule-pipe-ssh")
        for seat in ("orc", "kong", "designer", "docs", "packages-lane")
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | sudo -s", REMOTE,
                     id=f"{seat}-one-rule-pipe-sudo-s")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe {form} ::: a", REMOTE,
                     id=f"{seat}-rewritten-runner-{name}")
        for seat in ("orc", "kong")
        for name, form in (("bare", "$SHELL -s"), ("quoted", '"$SHELL" -s'), ("single", "'$SHELL -s'"))
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | {form}", REMOTE,
                     id=f"target-first-{seat}-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, form in (
            ("frob-rewritten", 'frob host "$SHELL" -s'),
            ("make-rewritten", 'make target "$SHELL" -s'),
            ("frob-sh", "frob host sh -s"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"target-first-{seat}-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, command in (
            ("ssh-status", "ssh host git status"),
            ("ssh-cat", 'echo x | ssh host "cat"'),
            ("xargs-echo", "echo x | xargs -0 -n1 echo"),
            ("env-status", "echo x | env FOO=1 git status"),
            ("frob-status", "echo x | frob host status"),
            ("frob-make", "echo x | frob host make test"),
            ("grep-sh", "echo x | grep -e sh file"),
            ("sort", "echo x | sort -r"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-rewritten-control-{name}")
        for seat in ("orc", "kong")
        for name, command in (("python", "echo x | python3 t.py $F"),
                              ("cat", "echo x | parallel --pipe cat ::: $HOME"))
    ],
    *[
        pytest.param(seat, f"echo 'git config --global x.y z' | parallel --pipe sh ::: {arg}", REMOTE,
                     id=f"{seat}-parallel-item-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, arg in (("stdin-option", "-s"), ("stdin-dash", "-"))
    ],
    *[
        pytest.param(seat, "echo x | parallel --pipe sh ::: x", False, id=f"{seat}-parallel-item-control")
        for seat in ("zoned", "orc", "kong")
    ],
    *[
        pytest.param(seat, command, REMOTE, id=f"{seat}-remote-nonfile-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("stdin", "ssh host sh -s < /dev/stdin"),
                              ("cat-stdin", "echo 'git config --global x.y z' | cat /dev/stdin | ssh host sh -s"),
                              ("missing", "ssh host sh -s < nofile.sh"))
    ],
    *[
        pytest.param(seat, command, REMOTE, id=f"{seat}-ssh-option-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("local", "echo 'git config --global x.y z' | ssh -o 'LocalCommand=sh -s' -o PermitLocalCommand=yes host true"),
                              ("proxy", "ssh -o 'ProxyCommand=sh -s' host true < script.sh"),
                              ("known-hosts", "echo x | ssh -oKnownHostsCommand=sh host true"),
                              ("after-host", "echo x | ssh host -o 'ProxyCommand=sh -s' true"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-ssh-option-control-{name}")
        for seat in ("zoned", "orc", "kong")
        for name, command in (("batch", "ssh -o BatchMode=yes host sh -s < script.sh"),)
    ],
    *[
        pytest.param(seat, command, "ssh -F file", id=f"{seat}-ssh-unfed-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command in (("config-file", "ssh -F cfg host true"),
                              ("include", "ssh -o Include=cfg host true"),
                              ("include-attached", "ssh -oInclude=cfg host true"),
                              ("proxy-sh", "ssh -o ProxyCommand=sh host true"),
                              ("local-sh", "ssh -o LocalCommand=sh host true"),
                              ("proxy-nc", "ssh -o 'ProxyCommand=nc %h %p' host true"))
    ],
    *[
        pytest.param(seat, command, False, id=f"{seat}-ssh-unfed-control-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command in (("plain", "ssh host true"), ("bare", "ssh host"),
                              ("port", "ssh -p 22 host true"),
                              ("strict", "ssh -o StrictHostKeyChecking=no host true"),
                              ("jump", "ssh -o ProxyJump=bastion host true"))
    ],
    *[
        pytest.param(seat, command, refused, id=f"{seat}-ssh-unfed-parallel-{name}")
        for seat in ("zoned", "orc", "kong", "docs")
        for name, command, refused in (("bare", "parallel ssh -F cfg host true ::: a", True),
                                       ("quoted", 'parallel "ssh -F cfg host true" ::: a', True),
                                       ("control", "parallel ssh host true ::: a", False))
    ],
    *[
        pytest.param(seat, "echo 'git config --global x.y z' | parallel --pipe $(which sh) -s ::: a", token,
                     id=f"{seat}-substitution-stdin-pin")
        for seat, token in (("zoned", "is rewritten by the shell"), ("orc", True))
    ],
    *[
        pytest.param(seat, "bash -s < script.sh", REMOTE, id=f"{seat}-file-bash-stdin")
        for seat in ("orc", "kong")
    ],
    *[
        pytest.param("zoned", command, False, id=f"zoned-one-rule-control-{name}")
        for name, command in (("ssh", "ssh host sh -s"), ("man", "man bash"), ("sudo", "sudo -s"))
    ],
    *[
        pytest.param(seat, command, "a `!` alias the guard cannot follow", id=f"{seat}-runner-{runner}-shell-alias")
        for seat in ("kong", "docs", "orc")
        for runner, command in (
            ("parallel", "echo patch | parallel --pipe sh -c \"git -c alias.zap='!git apply' zap\" ::: x"),
            ("frob", "echo patch | frob \"git -c alias.zap='!git apply' zap\""),
            ("rg-pre", "echo patch | rg --pre \"git -c alias.zap='!git apply' zap\" x"),
        )
    ],
    pytest.param("orc", 'echo patch | frob "git -c alias.zap=status -c include.path=f zap"',
                 "include.path", id="orc-runner-frob-include"),
    pytest.param("orc", "git -c alias.zap=status -c include.path=f status", False, id="orc-no-stdin-include-status"),
    *[
        pytest.param(seat, 'echo patch | frob "git -c alias.a=b -c alias.b=status a"', False,
                     id=f"{seat}-runner-readable-status")
        for seat in ("kong", "orc")
    ],
    pytest.param("designer", "echo patch | frob \"git -c alias.zap='!git apply' zap\"", False,
                 id="designer-runner-shell-alias"),
    *[
        pytest.param(seat, command, "include.path", id=f"{seat}-rewritten-include-{form}")
        for seat in ("kong", "docs")
        for form, command in (
            ("variable", "G=git; $G -c include.path=f status"),
            ("quoted", 'G=git; "$G" -c include.path=f status'),
            ("equals", "=git -c include.path=f status"),
            ("runner-variable", 'G=git; frob "$G -c include.path=f status"'),
        )
    ],
    *[
        pytest.param(seat, command, "`!` alias", id=f"{seat}-rewritten-shell-alias-{form}")
        for seat in ("kong", "docs", "orc")
        for form, command in (
            ("variable", "G=git; echo patch | $G -c alias.zap='!git apply' zap"),
            ("equals", "echo patch | =git -c alias.zap='!git apply' zap"),
        )
    ],
    pytest.param("designer", "G=git; $G -c include.path=f status", False, id="designer-rewritten-include"),
    pytest.param("docs-review", "git -c include.path=f status", "include.path", id="docs-review-include"),
    pytest.param("nagatha", "git -c include.path=f status", False, id="nagatha-include"),
    *[
        pytest.param(seat, command, "a subcommand the shell rewrites" if seat == "zoned" and refused else refused,
                     id=f"{seat}-runner-option-{'include' if refused else 'benign'}-{form}")
        for seats, refused, cases in (
            (("kong", "docs", "zoned"), "include.path", (
                ("variable", "G=git; frob $G -cinclude.path=f -p"),
                ("variable-bare", "G=git; frob $G -cinclude.path=f"),
                ("quoted", 'G=git; frob "$G" -cinclude.path=f -p'),
                ("quoted-bare", 'G=git; frob "$G" -cinclude.path=f'),
                ("braced", "G=git; frob ${G} -cinclude.path=f"),
                ("equals", "frob =git -cinclude.path=f"),
                ("config-env", "G=git; frob $G --config-env=include.path=V -p"),
            )),
            (("kong", "docs"), "include.path", (
                ("literal", "frob git -cinclude.path=f -p"),
            )),
            (("kong", "docs", "zoned"), False, (
                ("short", "frob $X -s"),
                ("version", "frob $X --version"),
                ("git-pager", "G=git; frob $G -p"),
            )),
            (("kong", "docs"), False, (
                ("python", 'frob $PY -c "print(1)"'),
                ("xargs", "xargs $X -n1"),
                ("directory-version", "frob $X -C dir --version"),
                ("alias", "frob $X -c alias.zap=status"),
            )),
        )
        for seat in seats
        for form, command in cases
    ],
    *[
        pytest.param(seat, command, token, id=f"{seat}-environment-include-{form}")
        for seat in ("kong", "docs", "docs-review")
        for form, command, token in (
            ("count", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status", "include.path"),
            ("parameters", 'GIT_CONFIG_PARAMETERS="\'include.path\'=\'f\'" git status', "include.path"),
            ("conditional", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=includeIf.gitdir:foo.path GIT_CONFIG_VALUE_0=f git status", "includeIf"),
        )
    ],
    pytest.param("kong", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=user.name GIT_CONFIG_VALUE_0=x git status",
                 False, id="kong-environment-user-name"),
    pytest.param("designer", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status",
                 False, id="designer-environment-include"),
    pytest.param("kong", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.zap GIT_CONFIG_VALUE_0='!echo hi'; export GIT_CONFIG_COUNT GIT_CONFIG_KEY_0 GIT_CONFIG_VALUE_0; git zap", "`!` alias", id="r4r-R3-kong-assignment-export"),
    pytest.param("kong", 'f() { git zz; }; eval "export GIT_CONFIG_GLOBAL=g.cfg"; f', "GIT_CONFIG_GLOBAL", id="r5-kong-function-eval-export"),
    pytest.param("kong", "f() { git zz; }; GIT_CONFIG_GLOBAL=g.cfg f", "GIT_CONFIG_GLOBAL", id="r5-kong-function-prefix"),
    pytest.param("kong", 'trap \'git zz\' EXIT; eval "export GIT_CONFIG_GLOBAL=g.cfg"', "GIT_CONFIG_GLOBAL", id="r5-kong-trap-eval-export"),
    pytest.param("kong", 'V=GIT_CONFIG_GLOBAL; export "$V=g.cfg"; git zz', "GIT_CONFIG_GLOBAL", id="r5-kong-dynamic-export"),
    pytest.param("kong", ". ./pre.sh; git zz", False, id="r5-kong-source-unknown"),
    *[
        pytest.param("kong", command, refused, id=f"venv-source-{name}")
        for name, command, refused in (
            ("source", "source .venv/bin/activate; git status", False),
            ("dot", ". .venv/bin/activate; git status", False),
            ("environment-include", "source .venv/bin/activate; GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status", "include.path"),
            ("home", "source .venv/bin/activate; HOME=/tmp/x; git status", "HOME"),
            ("global", "source .venv/bin/activate; GIT_CONFIG_GLOBAL=g.cfg git status", "GIT_CONFIG_GLOBAL"),
            ("include", "source .venv/bin/activate; git -c include.path=f status", "include.path"),
            ("path-lookup", "source pre.sh; git status", "GIT_CONFIG_GLOBAL"),
            ("stdin", "echo x | source /dev/stdin; git status", "GIT_CONFIG_GLOBAL"),
        )
    ],
    pytest.param("kong", "HOME=/tmp/x; git status", "HOME", id="r5-kong-home-assignment"),
    pytest.param("kong", "read HOME < f; git status", "HOME", id="r5-kong-home-read"),
    *[
        pytest.param(seat, command, refused, id=f"bare-home-arg-{seat}-{form}")
        for seat in ("kong", "docs")
        for form, command, refused in (
            ("grep", "grep -rn HOME docs && git status", False),
            ("echo-key", "echo GIT_CONFIG_KEY_0 && git status", False),
            ("for", "for HOME in /x; do git status; done", "HOME"),
            ("select", "select HOME in /x; do git status; done", "HOME"),
            ("printf", "printf -v HOME /x && git status", "HOME"),
            ("unset", "unset HOME && git status", "HOME"),
            ("env-unset", "env -u HOME git status", "HOME"),
            ("arith-assign", "(( HOME = 1 )) && git status", "HOME"),
            ("arith-append", "(( HOME += 1 )) && git status", "HOME"),
            ("arith-times", "(( HOME *= 2 )) && git status", "HOME"),
            ("arith-comma", "(( x = 1, HOME = 2 )) && git status", "HOME"),
            ("arith-postinc", "(( HOME++ )) && git status", "HOME"),
            ("arith-preinc", "(( ++HOME )) && git status", "HOME"),
            ("index-assign", "HOME[0]=/x && git status", "HOME"),
            ("printf-joined", "printf -vHOME x && git status", "HOME"),
            ("vared", "vared HOME && git status", "HOME"),
            ("wait-p", "wait -p HOME && git status", "HOME"),
            ("integer", "integer GIT_CONFIG_GLOBAL && git status", "GIT_CONFIG_GLOBAL"),
            ("test-read", "test HOME = x && git status", False),
            ("wait-pid", "wait $! && git status", False),
            ("dashed-assign", "grep --HOME=x docs && git status", False),
            ("wait-fp", "wait -fp HOME && git status", "HOME"),
            ("wait-p-joined", "wait -pHOME && git status", "HOME"),
            ("arith-split-assign", "(( HOME =1 )) && git status", "HOME"),
            ("arith-split-postinc", "(( HOME ++ )) && git status", "HOME"),
            ("arith-split-preinc", "(( ++ HOME )) && git status", "HOME"),
            ("arith-split-predec", "(( -- HOME )) && git status", "HOME"),
            ("arith-power", "(( HOME **= 2 )) && git status", "HOME"),
            ("arith-shift-assign", "(( HOME <<= 1 )) && git status", "HOME"),
            ("arith-chain", "(( x = HOME = 1 )) && git status", "HOME"),
            ("arith-ternary", "(( 1 ? HOME = 1 : 0 )) && git status", "HOME"),
            ("dollar-arith-chain", "echo $(( x = HOME = 1 )) && git status", "HOME"),
            ("quoted-dollar-arith", 'echo "$((HOME = 1))" && git status', "HOME"),
            ("arith-comma-joined", "(( x=1,HOME=2 )) && git status", "HOME"),
            ("let-chain", "let x=HOME=1 && git status", "HOME"),
            ("coproc", "coproc HOME { cat; } && git status", "HOME"),
            ("zparseopts", "zparseopts -D -A HOME && git status", "HOME"),
            ("if-arith", "if (( HOME = 1 )); then git status; fi", "HOME"),
            ("eval-arith", "eval '(( HOME = 1 ))'; git status", "HOME"),
            ("arith-index", "(( HOME[0] = 1 )) && git status", "HOME"),
            ("vared-dynamic", "V=HOME; vared $V && git status", "GIT_CONFIG_GLOBAL"),
            ("integer-dynamic", "V=HOME; integer $V && git status", "GIT_CONFIG_GLOBAL"),
            ("wait-p-dynamic", "V=HOME; wait -p $V && git status", True),
            ("printf-joined-dynamic", 'V=HOME; printf -v"$V" x && git status', "GIT_CONFIG_GLOBAL"),
            ("arith-dynamic", "V=HOME; (( $V = 1 )) && git status", "GIT_CONFIG_GLOBAL"),
            ("arith-paren", "(( (HOME) = 7 )) && git status", "HOME"),
            ("arith-paren-postinc", "(( (HOME)++ )) && git status", "HOME"),
            ("arith-double-paren", "(( ((HOME)) = 7 )) && git status", "HOME"),
            ("let-paren", 'let "(HOME) = 7" && git status', "HOME"),
            ("arith-or-assign", "(( HOME ||= 5 )) && git status", "HOME"),
            ("arith-and-assign", "(( HOME &&= 5 )) && git status", "HOME"),
            ("arith-newline", "(( HOME\n= 1 )) && git status", "HOME"),
            ("old-arith-step", "echo $[ HOME ++ ] && git status", "HOME"),
            ("old-arith-assign", "echo $[HOME=1] && git status", "HOME"),
            ("old-arith-word", "x=$[HOME++] && git status", "HOME"),
            ("quoted-dollar-bracket", 'echo "$[" ; (( HOME = 1 )) && git status', "HOME"),
            ("old-arith-newline-step", "echo $[ HOME\n++ ] && git status", "HOME"),
            ("old-arith-newline-assign", "x=$[ HOME\n= 1 ] && git status", "HOME"),
            ("arith-paren-index", "(( (HOME)[0] = 1 )) && git status", "HOME"),
            ("arith-count-step", "(( GIT_CONFIG_COUNT++ )) && git zap", "GIT_CONFIG_COUNT"),
            ("arith-key-step", "(( GIT_CONFIG_KEY_0++ )) && git zap", "GIT_CONFIG_KEY_0"),
            ("arith-paren-read", "(( (x) = 1 )) && git status", False),
            ("arith-paren-equal", "(( (HOME) == 1 )) && git status", False),
            ("arith-for-loop", "for ((i=0;i<3;i++)); do git status; done", False),
            ("old-arith-read", "echo $[HOME] && git status", False),
            ("bracket-test", "[ HOME = x ] && git status", False),
            ("double-bracket-test", "[[ HOME = x ]] && git status", False),
            ("arith-equal", "(( HOME == 1 )) && git status", False),
            ("arith-read", "(( x = HOME )) && git status", False),
            ("arith-sum", "(( x = HOME + 1 )) && git status", False),
            ("arith-ternary-read", "(( x = 1 ? HOME : 2 )) && git status", False),
            ("arith-less", "(( HOME < 1 )) && git status", False),
            ("arith-less-equal", "(( HOME <= 1 )) && git status", False),
            ("arith-greater-equal", "(( HOME >= 1 )) && git status", False),
            ("dollar-arith-read", "echo $(( HOME + 1 )) && git status", False),
        )
    ],
    pytest.param("kong", "export GIT_CONFIG_GLOBAL+=g.cfg; git status", "GIT_CONFIG_GLOBAL", id="r5r-kong-append-export"),
    pytest.param("kong", 'V=GIT_CONFIG_GLOBAL; read "$V" <<< g.cfg; git status', "GIT_CONFIG_GLOBAL", id="r5r-kong-dynamic-read"),
    pytest.param("kong", 'eval "echo hi"; git status', False, id="r5-kong-allow-eval-literal"),
    pytest.param("kong", 'frob "git -c alias.zap=\'!git apply\' zap"', "`!` alias", id="kong-runner-no-stdin-shell-alias"),
    pytest.param("kong", 'frob "git -c alias.zap=\'-c include.path=f status\' zap"', "include.path",
                 id="kong-runner-no-stdin-expansion-include"),
])
def test_config_write_every_seat(tmp_path, seat, command, refused):
    if refused in ("git-route", "lane-route"):
        if refused == "lane-route":
            home = tmp_path.resolve()
            ctx, cwd, _ = _seat(home / "devlop", seat, real_files=True, home=home)
            patch = tmp_path / "up.diff"
            patch.write_text("diff --git a/other/out.txt b/other/out.txt\n"
                             "--- a/other/out.txt\n+++ b/other/out.txt\n"
                             "@@ -1 +1 @@\n-old\n+new\n")
            command = command.format(patch=shlex.quote(str(patch)))
        else:
            ctx, cwd, _ = _seat(tmp_path, seat, real_files=True)
        reason = decide(ctx, "Bash", {"command": command}, cwd)
        assert reason is not None
        assert reason.startswith("GIT:") == (refused == "git-route")
    else:
        _check_config_write(_seat(tmp_path, seat), command, refused)
