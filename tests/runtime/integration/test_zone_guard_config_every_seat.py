# codechi:test zit
import shlex

import pytest

from dan.hooks.zone_guard.decide import decide
from zone_guard_config_seats import REMOTE, check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("kong", "echo 'unclosed", "could not read this command line", id="staff-unreadable-kong"),
    pytest.param("docs", "rm docs/de''sign/x.md 'x", "could not read this command line", id="staff-unreadable-quote-split-docs"),
    pytest.param("designer", "echo 'unclosed", "could not read this command line", id="staff-unreadable-designer"),
    pytest.param("kong", 'x=\'$(touch f)\'; echo "${x@P}"', "expands a prompt string", id="staff-prompt-expansion-kong"),
    pytest.param("kong", "PS4='$(touch f)'; set -x; true", False, id="staff-ps4-unchanged-kong"),
    pytest.param("orc", "X=PS4; printf -v $X %s x; set -x; true", "bash expands PS4 before each traced command", id="staff-ps4-printf-dynamic-orc"),
    pytest.param("orc", "read P?? < /dev/null; set -x; true", "bash expands PS4 before each traced command", id="staff-ps4-read-glob-orc"),
    pytest.param("kong", "X=PS4; printf -v $X %s x; set -x; true", False, id="staff-ps4-printf-dynamic-kong"),
    pytest.param("docs", "X=PS4; printf -v $X %s x; set -x; true", False, id="staff-ps4-printf-dynamic-docs"),
    pytest.param("kong", "n=x; export $n=y", False, id="staff-runtime-name-unchanged-kong"),
    pytest.param("packages-lane", 'n=x; printf -v "$n" %s y', False, id="unwalled-runtime-name-unchanged-packages-lane"),
    pytest.param("designer", "git apply missing.diff", False, id="designer-unread-patch-exempt"),
    *(pytest.param(seat, "git -c core.pager=X status", ("`-c core.pager=X`", "makes git run a program"),
                   id=f"program-key-core-{seat}")
      for seat in ("kong", "docs", "docs-review", "zoned", "walled")),
    pytest.param("kong", "git -c pager.log=X log", ("`-c pager.log=X`", "makes git run a program"),
                 id="program-key-pager-log-kong"),
    pytest.param("kong", "git --config-env=core.pager=V status",
                 ("`--config-env=core.pager=V`", "makes git run a program"), id="program-key-config-env-kong"),
    *(pytest.param(seat, 'git -c "alias.st=-c core.pager=X status" st',
                   ("`-c core.pager=X`", "makes git run a program"), id=f"program-key-alias-{seat}")
      for seat in ("kong", "zoned")),
    *(pytest.param(seat, "git -c alias.x='!git -c core.pager=X log' x", "a `!` alias the guard cannot follow",
                   id=f"program-key-shell-alias-{seat}")
      for seat in ("kong", "docs", "docs-review")),
    *(pytest.param(seat, "git config --local alias.x '-c core.pager=X log' && git x",
                   ("`-c core.pager=X`", "makes git run a program"), id=f"program-key-line-alias-{seat}")
      for seat in ("kong", "docs", "docs-review")),
    *(pytest.param(seat, "git config --local alias.x '!git -c core.pager=X log' && git x",
                   "a `!` alias the guard cannot follow", id=f"program-key-line-shell-alias-{seat}")
      for seat in ("kong", "docs", "docs-review")),
    *(pytest.param(seat, 'cd "$X" && git x', ("git `x`", "cannot tell which folder"),
                   id=f"alias-unknown-folder-{seat}") for seat in ("kong", "docs", "docs-review")),
    pytest.param("kong", "git config --local alias.x log && git x", False, id="line-alias-plain-kong"),
    pytest.param("kong", 'cd "$X" && git status', False, id="unknown-folder-builtin-kong"),
    *(pytest.param(seat, 'cd "$X" && parallel \'git status\' ::: x', False,
                   id=f"ff-aub-runner-builtin-{seat}") for seat in ("kong", "docs")),
    *[pytest.param(seat, command, ("git `x`", "cannot tell which folder"),
                   id=f"ff-aub-unknown-{form}-{seat}")
      for seat in ("kong", "docs")
      for form, command in (
          ("git-c", 'cd "$X" && git -C . x'),
          ("env-c", 'cd "$X" && env -C . git x'),
          ("sudo-d", 'cd "$X" && sudo -D . git x'),
      )],
    pytest.param("kong", 'cd "$X" && git -C ~/x status', False, id="ff-aub-home-git-c"),
    pytest.param("kong", 'cd "$X" && env -C ~/x git status', False, id="ff-aub-home-env-c"),
    pytest.param("kong", 'cd "$X" && cd ~/x && git x', False, id="ff-aub-home-cd"),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X git status",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-environment-pair-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X make build",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-make-{seat}")
      for seat in ("kong", "docs", "docs-review", "zoned", "walled")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X npm install",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-npm-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X ./script.sh",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-script-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X sh script.sh",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-shell-script-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X; make build",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-exported-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X ccwuji status",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-ccwuji-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X "
                   "codeteam-land team.toml queue", ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-codeteam-land-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "sh -c 'GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X make build'",
                   ("`GIT_CONFIG_KEY_0=core.pager`", "makes git run a program"),
                   id=f"program-key-any-command-nested-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_PARAMETERS=\"'core.pager=X'\" make build",
                   ("GIT_CONFIG_PARAMETERS", "makes git run a program"),
                   id=f"program-key-any-command-parameters-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=user.name GIT_CONFIG_VALUE_0=X make build", False,
                   id=f"program-key-any-command-harmless-{seat}") for seat in ("kong", "zoned", "walled")),
    *(pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0=X make build", False,
                   id=f"program-key-any-command-unrestricted-{seat}") for seat in ("designer", "orc")),
    *(pytest.param(seat, "git -c core.pager=X status", False, id=f"program-key-unrestricted-{seat}")
      for seat in ("designer", "orc")),
    *(pytest.param(seat, "git status", False, id=f"program-key-status-{seat}")
      for seat in ("kong", "zoned")),
    *(pytest.param(seat, "git -c core.sshCommand='ssh -F cfg' fetch",
                   "an ssh -F file" if seat == "designer" else "-F", id=f"ssh-config-file-{seat}")
      for seat in ("zoned", "orc", "kong", "docs", "designer")),
    *(pytest.param(seat, "git -c core.sshCommand='/usr/bin/timeout 300 ssh -o ConnectTimeout=20 "
                   "-o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes' fetch", False,
                   id=f"ssh-seat-command-{seat}") for seat in ("orc", "designer")),
    *[
        pytest.param(seat, command, refused, id=f"ssh-route-{name}-{seat}")
        for seat in ("zoned", "orc", "kong", "docs", "designer")
        for environment in ["an ssh -F file" if seat in ("orc", "designer") else "makes git run a program"]
        for name, command, refused in (
            ("env-pair", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.sshCommand "
             "GIT_CONFIG_VALUE_0='ssh -F cfg' git fetch", environment),
            ("env-parameters", "GIT_CONFIG_PARAMETERS=\"'core.sshCommand=ssh -F cfg'\" git fetch", environment),
            ("ssh-command-env", "GIT_SSH_COMMAND='ssh -F cfg' git fetch", "an ssh -F file"),
            ("ssh-program-unread", 'GIT_SSH="$X" git fetch', "the guard cannot read the ssh command"),
            ("clone-c", "git clone -c core.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
            ("clone-config", "git clone --config core.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
            ("clone-config-equals", "git clone --config=core.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
            ("clone-config-abbreviated", "git clone --conf core.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
            ("alias", "git -c \"alias.x=-c 'core.sshCommand=ssh -F cfg' fetch\" x", "an ssh -F file"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"ssh-route-{name}-{seat}")
        for seat in ("orc", "designer")
        for name, command in (
            ("command-env-control", "GIT_SSH_COMMAND='/usr/bin/timeout 300 ssh -o BatchMode=yes' git fetch"),
            ("program-control", "GIT_SSH=ssh git fetch"),
        )
    ],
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
    pytest.param("zoned", "git -C /etc apply up.diff", "git-route", id="route-apply-unreadable"),
    pytest.param("zoned", 'sometool "git apply up.diff"', "git-route", id="route-unlisted-runner"),
    pytest.param("zoned", 'echo x | sometool "git apply up.diff"', "git-route", id="route-piped-runner"),
    pytest.param("zoned", "git apply {patch}", "lane-route", id="route-readable-outside-zone"),
    pytest.param("zoned", "git config --global x.y z",
                 ("git config write outside the clone", "git config --local KEY VALUE"), id="zoned-write"),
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
    pytest.param("kong", "parallel 'git config --global x.y z\necho \"' ::: a", "could not read this command line",
                 id="kong-parallel-unclosed"),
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
    pytest.param("orc", "git -c alias.zap=status -c include.path=f status", "include.path", id="orc-no-stdin-include-status"),
    *[
        pytest.param(seat, command, token, id=f"{seat}-no-stdin-include-{form}")
        for seat in ("zoned", "walled", "orc")
        for form, command, token in (
            ("builtin", "git -c include.path=f status", "include.path"),
            ("builtin-conditional", "git -c includeIf.gitdir:x.path=f status", "includeIf"),
            ("builtin-config-env", "git --config-env=include.path=V status", "include.path"),
            ("alias-expansion", "git -c alias.zap='-c include.path=f status' zap", "include.path"),
            ("alias-option", "git -c alias.zap=status -c include.path=f zap", "include.path"),
            ("alias-config-env", "git -c alias.zap='--config-env=include.path=V status' zap", "include.path"),
            ("environment", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status",
             "include.path"),
        )
        if form != "environment" or seat != "zoned"
    ],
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
    pytest.param("designer", "G=git; $G -c include.path=f status", "include.path", id="designer-rewritten-include-refused"),
    pytest.param("docs-review", "git -c include.path=f status", "include.path", id="docs-review-include"),
    pytest.param("director", "git -c include.path=f status", "a Director seat is read-only", id="director-include"),
    pytest.param("nagatha", "git -c include.path=f status", False, id="nagatha-include"),
    *[
        pytest.param(seat, command,
                     ("`--config-env=include.path=V`" if form == "config-env" else "a subcommand the shell rewrites")
                     if seat == "zoned" and refused else refused,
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


@pytest.mark.parametrize("seat,value,command,refused", [
    *[
        pytest.param(seat, value, "git x", "an ssh -F file", id=f"ff-ssh-config-alias-{name}-{seat}")
        for seat in ("zoned", "walled", "designer", "packages-lane")
        for name, value in (("carry", "-c core.sshCommand='ssh -F cfg' fetch"),
                            ("body", "!ssh -F cfg host"))
    ],
    *(pytest.param(seat, None, "git x", ("git `x`", "cannot read"),
                   id=f"ff-ssh-config-alias-unread-{seat}") for seat in ("designer", "zoned", "packages-lane")),
    *(pytest.param(seat, "-c core.pager=X log", "git x", ("`-c core.pager=X`", "makes git run a program"),
                   id=f"program-key-clone-alias-{seat}") for seat in ("zoned", "kong")),
    pytest.param("zoned", "log", "git x", False, id="program-key-clone-alias-plain-zoned"),
    pytest.param("kong", "-c core.pager=X log", "git -C /tmp config --local alias.x log && git x",
                 "git `x`", id="line-alias-other-folder-kong"),
    pytest.param("zoned", "update-ref refs/heads/zone/x HEAD",
                 'cd "$X" && git config --local alias.x log && git -C {clone} x',
                 "git `x`", id="ff-mwn-unknown-cd-clone-alias"),
    *[pytest.param("zoned", "update-ref refs/heads/zone/x HEAD", command, "git `x`",
                   id=f"ff-aub-unknown-clone-alias-{form}")
      for form, command in (
          ("env-c", 'cd "$X" && env -C . git config --local alias.x log && git -C {clone} x'),
          ("sudo-d", 'cd "$X" && sudo -D . git config --local alias.x log && git -C {clone} x'),
          ("git-c", 'cd "$X" && git -C . config --local alias.x log && git -C {clone} x'),
      )],
    pytest.param("zoned", "update-ref refs/heads/zone/x HEAD",
                 "git -c alias.w='config --file f' w alias.x log && git x",
                 "git `x`", id="ff-mwn-file-write-clone-alias"),
])
def test_config_write_clone_alias(tmp_path, seat, value, command, refused):
    ctx, cwd, packages_only = config_seat(tmp_path, seat)
    ctx.ports.git.init(cwd)
    if value is None:
        ctx.ports.git.missing_folders.add(cwd)
    else:
        ctx.ports.git.set_config(cwd, "alias.x", value)
    check_config_write((ctx, cwd, packages_only), command.replace("{clone}", shlex.quote(cwd)), refused)
