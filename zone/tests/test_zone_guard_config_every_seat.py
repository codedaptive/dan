# codechi:test zit
import shlex

import pytest

from dan.hooks.zone_guard.decide import decide
from zone_guard_config_seats import REMOTE, check_config_write, config_seat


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
    *[
        pytest.param(seat, command, refused, id=f"ff-sec-rbash-{seat}-{name}")
        for seat in ("kong", "docs", "zoned")
        for name, command, refused in (
            ("pipe", "echo x | rbash", REMOTE),
            ("file", "rbash -s < script.sh", REMOTE),
            *((f"pipe-{shell}", f"echo 'git config --global x.y z' | {shell} -s", REMOTE)
              for shell in ("rzsh", "yash", "posh", "rksh", "oksh", "loksh", "pdksh", "lksh")),
            ("version", "rbash --version", False),
        )
    ],
    pytest.param("zoned", "rbash -c 'git branch -D zone/x'", "zone/x", id="ff-sec-rbash-zoned-branch"),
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
    pytest.param("orc", 'echo x | parallel --pipe "A=\'1 2\' sudo" -s', REMOTE,
                 id="orc-parallel-quoted-assignment-sudo-stdin"),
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
    pytest.param("kong", 'frob "git -c alias.zap=\'!git apply\' zap"', "`!` alias", id="kong-runner-no-stdin-shell-alias"),
    pytest.param("kong", 'frob "git -c alias.zap=\'-c include.path=f status\' zap"', "include.path",
                 id="kong-runner-no-stdin-expansion-include"),
])
def test_config_write_every_seat(tmp_path, seat, command, refused):
    if refused in ("git-route", "lane-route"):
        if refused == "lane-route":
            home = tmp_path.resolve()
            ctx, cwd, _ = config_seat(home / "devlop", seat, real_files=True, home=home)
            patch = tmp_path / "up.diff"
            patch.write_text("diff --git a/other/out.txt b/other/out.txt\n"
                             "--- a/other/out.txt\n+++ b/other/out.txt\n"
                             "@@ -1 +1 @@\n-old\n+new\n")
            command = command.format(patch=shlex.quote(str(patch)))
        else:
            ctx, cwd, _ = config_seat(tmp_path, seat, real_files=True)
        reason = decide(ctx, "Bash", {"command": command}, cwd)
        assert reason is not None
        assert reason.startswith("GIT:") == (refused == "git-route")
    else:
        check_config_write(config_seat(tmp_path, seat), command, refused)


def test_kong_alias_apply_workshop_file(tmp_path):
    tmp_path = tmp_path.resolve()
    setup = config_seat(tmp_path, "kong", real_files=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text('workshop_files = ["workshop.md"]\n' + manifest.read_text())
    (tmp_path / ".git").mkdir()
    patch = tmp_path / "change.diff"
    patch.write_text("diff --git a/workshop.md b/workshop.md\n"
                     "--- a/workshop.md\n+++ b/workshop.md\n"
                     "@@ -1 +1 @@\n-old\n+new\n")
    check_config_write(setup, f'frob "git -c alias.zap=apply zap {shlex.quote(str(patch))}"', "workshop_files")
