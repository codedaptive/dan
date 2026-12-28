# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, command, refused, id=f"ssh-route-{name}-{seat}")
        for seat in ("zoned", "walled", "orc", "kong", "docs", "designer")
        for name, command, refused in (
            ("parameters-unreadable", "GIT_CONFIG_PARAMETERS=\"'core.sshCommand=ssh -F cfg' 'x\" git fetch",
             ("GIT_CONFIG_PARAMETERS", "the guard cannot read")),
            ("clone-bundled", "git clone -qc core.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
            ("clone-bundled-glued", "git clone -qccore.sshCommand='ssh -F cfg' host:r d", "an ssh -F file"),
        )
    ],
    *(pytest.param(seat, "git -c \"alias.x=!git -c 'core.sshCommand=ssh -F cfg' fetch\" x", "an ssh -F file",
                   id=f"ssh-route-shell-alias-{seat}") for seat in ("zoned", "designer")),
    *(pytest.param(seat, "git -c \"alias.x=!git -c 'core.sshCommand=ssh -F cfg' fetch\" x",
                   "a `!` alias the guard cannot follow",
                   id=f"ssh-route-shell-alias-{seat}") for seat in ("kong", "docs")),
    *[
        pytest.param(seat, command, refused, id=f"ssh-route-{name}-{seat}")
        for seat, refused in (("zoned", "an ssh -F file"), ("walled", "an ssh -F file"),
                              ("designer", "an ssh -F file"), ("packages-lane", "an ssh -F file"),
                              ("orc", "a `!` alias the guard cannot follow"))
        for name, command in (
            ("alias-body-shell", "git -c \"alias.x=!sh -c 'git -c core.sshCommand=\\\"ssh -F cfg\\\" fetch'\" x"),
            ("alias-body-ssh", "git -c alias.x='!ssh -F cfg host' x"),
            ("alias-args-ssh", "git -c alias.x='!ssh' x -F cfg host"),
            ("alias-body-runner", "git -c \"alias.x=!xargs git -c 'core.sshCommand=ssh -F cfg' fetch\" x"),
        )
    ],
    *[
        pytest.param(seat, command, "an ssh -F file", id=f"ssh-route-{name}-{seat}")
        for seat in ("zoned", "walled", "designer", "packages-lane")
        for name, command in (
            ("alias-carry-argv", "git -c alias.y='-c core.sshCommand=\"ssh -F cfg\" fetch' -c alias.x='!git y' x"),
            ("alias-carry-count", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=alias.y "
             "GIT_CONFIG_VALUE_0='-c core.sshCommand=\"ssh -F cfg\" fetch' git -c alias.x='!git y' x"),
            ("alias-carry-parameters", "GIT_CONFIG_PARAMETERS=\"'alias.y=-c core.sshCommand=\\\"ssh -F cfg\\\" fetch'\" "
             "git -c alias.x='!git y' x"),
        )
    ],
    *[
        pytest.param(seat, command, False, id=f"ssh-route-{name}-{seat}")
        for seat in ("zoned", "designer")
        for name, command in (
            ("alias-body-recursion-control", "git -c alias.x='!git x' x"),
            ("alias-carry-status-control", "git -c alias.y=status -c alias.x='!git y' x"),
        )
    ],
    *(pytest.param(seat, "git -c alias.x='!git x a' x", ("GIT:", "10 deep"),
                   id=f"ssh-route-growing-alias-{seat}") for seat in ("zoned", "designer")),
    *(pytest.param(seat, "git -C ~+/r zap", refused, id=f"ssh-route-dir-stack-c-alias-{seat}")
      for seat, refused in (("orc", ("git `zap`", "cannot read")), ("designer", ("git `zap`", "cannot read")),
                            ("packages-lane", "the folder `~+/r`"))),
    *(pytest.param(seat, 'GIT_CONFIG_PARAMETERS="$X" git fetch',
                   ("GIT_CONFIG_PARAMETERS", "the guard cannot read"),
                   id=f"ssh-route-parameters-unread-value-git-{seat}")
      for seat in ("orc", "designer", "packages-lane")),
    *(pytest.param(seat, 'GIT_CONFIG_PARAMETERS="$X" make build',
                   ("GIT_CONFIG_PARAMETERS", "the guard cannot read"),
                   id=f"ssh-route-parameters-unread-value-make-{seat}")
      for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_PARAMETERS=\"'core.pager=X' 'y\" make build",
                   ("GIT_CONFIG_PARAMETERS", "the guard cannot read"),
                   id=f"ssh-route-make-parameters-unreadable-{seat}") for seat in ("kong", "zoned")),
    *(pytest.param(seat, "GIT_CONFIG_PARAMETERS=\"'user.name=x'\" git status", False,
                   id=f"ssh-route-parameters-readable-{seat}") for seat in ("kong", "designer")),
    pytest.param("orc", "git clone -b main host:r d", False, id="ssh-route-clone-branch-control-orc"),
])
def test_ssh_routes(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)


@pytest.mark.parametrize("seat,folder,command,refused", [
    *[
        pytest.param(seat, "home", "git -C '~/r' x", refused, id=f"ssh-folder-quoted-tilde-alias-{seat}")
        for seat, refused in (("orc", "a `!` alias the guard cannot follow"),
                              ("designer", "GIT:git `x` with `~/r` set from `$`, a backtick or `~`: "
                                           "the guard cannot read the alias; run the git commands the alias stands for by name"),
                              ("packages-lane", "the folder `~/r`"))
    ],
    *[pytest.param("designer", "home", f"{prefix} git -C ~/r x",
                   "GIT:git `x` with `~/r` set from `$`, a backtick or `~`: "
                   "the guard cannot read the alias; run the git commands the alias stands for by name",
                   id=f"ssh-folder-home-{name}-designer")
      for name, prefix in (("assignment", "HOME=/x;"), ("export", "export HOME=/x;"),
                           ("prefix", "HOME=/x"), ("env", "env HOME=/x"))],
    *(pytest.param(seat, "home", "git -C ~/r submodule status", False,
                   id=f"ssh-folder-unquoted-tilde-submodule-{seat}")
      for seat in ("orc", "designer", "packages-lane")),
    *[pytest.param(seat, folder, command, refused, id=f"ssh-folder-{name}-{seat}")
      for seat, refused in (("orc", "a `!` alias the guard cannot follow"),
                            ("designer", "an ssh -F file"), ("packages-lane", "an ssh -F file"),
                            ("zoned", "an ssh -F file"), ("walled", "an ssh -F file"))
      for name, folder, command in (("unquoted-tilde-alias", "home", "git -C ~/r x"),
                                    ("unquoted-tilde-root-alias", "home-root", "git -C ~ x"))],
    *[pytest.param(seat, "home", f"git -C {value} x", refused, id=f"ssh-folder-{name}-{seat}")
      for name, value, by_seat in (
          ("tilde-user", "~user/r", ("an alias from git config the guard cannot read", "cannot read the alias")),
          ("tilde-plus", "~+/r", ("an alias from git config the guard cannot read",) * 2),
          ("tilde-minus", "~-/r", ("an alias from git config the guard cannot read",) * 2),
          ("tilde-number", "~2/r", ("an alias from git config the guard cannot read",) * 2))
      for seat, refused in (("orc", by_seat[0]), ("designer", by_seat[1]), ("packages-lane", f"`{value}`"))],
    *[pytest.param(seat, "home", f"git -C {value} x", refused, id=f"ssh-folder-{name}-{seat}")
      for seat, refused in (("orc", "an alias from git config the guard cannot read"),
                            ("designer", "cannot read the alias"),
                            ("packages-lane", "cannot read the alias"), ("zoned", "cannot read the alias"))
      for name, value in (("tilde-glob", "~/r*"), ("tilde-brace", "~/{r,s}"), ("tilde-bracket", "~/[r]"))],
    *[pytest.param(seat, "home", f"git {option} x", "`~/x`", id=f"ssh-folder-{name}-{seat}")
      for seat in ("orc", "designer", "packages-lane")
      for name, option in (("git-dir-tilde", "--git-dir ~/x"), ("work-tree-tilde", "--work-tree ~/x"),
                           ("core-worktree-tilde", "-c core.worktree=~/x"))],
    *(pytest.param(seat, "cwd", "git --config-env=core.pager=$V x", "`--config-env=core.pager=$V`",
                   id=f"ssh-folder-config-env-dollar-word-{seat}") for seat in ("designer", "zoned")),
    pytest.param("zoned", "cwd", 'cd "$X" && git x', "an ssh -F file", id="ssh-folder-unknown-zoned"),
])
def test_ssh_folder_config(tmp_path, seat, folder, command, refused):
    ctx, cwd, packages_only = config_seat(tmp_path, seat, home=tmp_path / "home")
    target = str(ctx.HOME / "r") if folder == "home" else str(ctx.HOME) if folder == "home-root" else cwd
    ctx.ports.files.ensure_folder(target)
    ctx.ports.git.init(target)
    ctx.ports.git.set_config(target, "alias.x", "!ssh -F cfg host")
    check_config_write((ctx, cwd, packages_only), command, refused)
