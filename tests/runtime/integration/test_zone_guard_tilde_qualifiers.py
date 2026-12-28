# codechi:test zit
import os
from pathlib import Path
import subprocess

import pytest

from dan.program.hooks import LocalPorts
from zone_guard_config_seats import check_config_write, config_seat


_SOURCED_TILDE_R = (
    "GIT:git -C `~/r` with a source on the line: the sourced file can set HOME, "
    "so the guard cannot tell which folder `~/r` is; write the folder out in place of `~`"
)
_SOURCED_TILDE_BARE = (
    "GIT:git -C `~` with a source on the line: the sourced file can set HOME, "
    "so the guard cannot tell which folder `~` is; write the folder out in place of `~`"
)
_REDIRECTED_CONFIG = (
    "PKG:git `status` with `GIT_CONFIG_GLOBAL`: the guard cannot read redirected git config; "
    "run git without redirected config"
)


@pytest.mark.parametrize("seat,command,refused", [
    *[
        pytest.param(seat, f"git -C {word} zap",
                     f"the guard could not read the zsh glob qualifier `{word}`; name the files without the qualifier",
                     id=f"qualifier-{name}-{seat}")
        for seat in ("orc", "designer", "packages-lane", "zoned")
        for name, word in (("directory", "~/r(/)"), ("null", "~/r(N)"))
    ],
    *[
        pytest.param(seat, f"{command} {word}(N){suffix}",
                     f"the guard could not read the zsh glob qualifier `{word}(N)`; name the files without the qualifier",
                     id=f"quoted-qualifier-{name}-{seat}")
        for seat, command, suffix in (("orc", "git -C", " zap"), ("designer", "git -C", " zap"),
                                      ("packages-lane", "ls", ""), ("zoned", "ls", ""))
        for name, word in (("double", '"~/r"'), ("partial", '"~"/r'),
                           ("escaped", r'\~/r'), ("single", "'~/r'"))
    ],
    *[
        pytest.param(seat, f"git -C {word} zap", refused.format(word=word), id=f"glob-{name}-{seat}")
        for seat, refused in (
            ("orc", "GIT:git `zap` runs an alias from git config the guard cannot read: "
                    "run the git commands the alias stands for by name"),
            ("designer", "GIT:git `zap` with `{word}` set from `$`, a backtick or `~`: "
                         "the guard cannot read the alias; run the git commands the alias stands for by name"),
            ("packages-lane", "GIT:git `zap` with `{word}` set from `$`, a backtick or `~`: "
                              "the guard cannot read the alias, and a lane may not move its zone ref "
                              "(the guard's generated-write check reads the request's base from it); "
                              "run the git commands the alias stands for by name"),
            ("zoned", "GIT:git `zap` with `{word}` set from `$`, a backtick or `~`: "
                      "the guard cannot read the alias, and a lane may not move its zone ref "
                      "(the guard's generated-write check reads the request's base from it); "
                      "run the git commands the alias stands for by name"),
        )
        for name, word in (("caret", "~/r^x"), ("hash", "~/r#"))
    ],
    *[
        pytest.param(seat, f"{prefix} git -C ~/r zap", refused, id=f"home-{name}-{seat}")
        for seat, refused in (
            ("designer", "GIT:git `zap` with `~/r` set from `$`, a backtick or `~`: "
                         "the guard cannot read the alias; run the git commands the alias stands for by name"),
            ("zoned", "GIT:git `zap` with `~/r` set from `$`, a backtick or `~`: "
                      "the guard cannot read the alias, and a lane may not move its zone ref "
                      "(the guard's generated-write check reads the request's base from it); "
                      "run the git commands the alias stands for by name"),
        )
        for name, prefix in (("assignment", "HOME=/x;"), ("export", "export HOME=/x;"))
    ],
    *[
        pytest.param("designer", f"{prefix} git -C ~/r zap",
                     "GIT:git `zap` with `~/r` set from `$`, a backtick or `~`: "
                     "the guard cannot read the alias; run the git commands the alias stands for by name",
                     id=f"home-{name}-designer")
        for name, prefix in (("prefix", "HOME=/x"), ("env", "env HOME=/x"))
    ],
    *[
        pytest.param("designer", f"{prefix} git -C ~/r zap",
                     "GIT:git `zap` with `HOME`, `~/r` set from `$`, a backtick or `~`: "
                     "the guard cannot read the alias; run the git commands the alias stands for by name",
                     id=f"home-{name}-designer")
        for name, prefix in (("declare", "declare HOME=/x;"), ("read", "read HOME;"),
                             ("printf", "printf -v HOME /x;"))
    ],
    *[
        pytest.param(seat, command, expected, id=f"sourced-tilde-{name}-{seat}")
        for seat in ("orc", "designer")
        for name, command, expected in (
            ("source", "source f; git -C ~/r status", _SOURCED_TILDE_R),
            ("dot", ". f; git -C ~/r status", _SOURCED_TILDE_R),
            ("quoted", 'source f; git -C "~/r" status', _SOURCED_TILDE_R),
            ("bare", "source f; git -C ~ status", _SOURCED_TILDE_BARE),
            ("control", "git -C ~/r status", False),
        )
    ],
    *[
        pytest.param(seat, command, expected, id=f"sourced-tilde-{name}-{seat}")
        for seat, expected in (("orc", _REDIRECTED_CONFIG), ("designer", _SOURCED_TILDE_R))
        for name, command in (
            ("after", "git -C ~/r status; source f"),
            ("loop", "for i in 1 2; do git -C ~/r status; source f; done"),
            ("function", "f() { git -C ~/r status; }; source x; f"),
            ("eval-loop", 'for i in 1 2; do git -C ~/r status; eval "source f"; done'),
            ("dot-loop", "for i in 1 2; do git -C ~/r status; . f; done"),
        )
    ],
    pytest.param("designer", "source f; git -C $HOME/r status",
                 "GIT:git -C `$HOME/r` with a source on the line: the sourced file can set HOME, "
                 "so the guard cannot tell which folder `$HOME/r` is; write the folder out in place of `~`",
                 id="sourced-tilde-home-plain-designer"),
    pytest.param("designer", "git -C ${HOME}/r status; source f",
                 "GIT:git -C `${HOME}/r` with a source on the line: the sourced file can set HOME, "
                 "so the guard cannot tell which folder `${HOME}/r` is; write the folder out in place of `~`",
                 id="sourced-tilde-home-braced-designer"),
    *(pytest.param(seat, "c=source; $c f; git -C ~/r status", _SOURCED_TILDE_R,
                   id=f"sourced-tilde-variable-{seat}")
      for seat in ("orc", "designer")),
    pytest.param("designer", "ls ~/r(N)",
                 "the guard could not read the zsh glob qualifier `~/r(N)`; name the files without the qualifier",
                 id="ls-tilde-qualifier-designer"),
    pytest.param("designer", "ls ~/r", False, id="ls-tilde-control-designer"),
    *(pytest.param(seat, "git -C ~/r zap", False, id=f"home-control-{seat}")
      for seat in ("orc", "designer", "packages-lane", "zoned")),
])
def test_tilde_alias_folder(tmp_path, seat, command, refused):
    ctx, cwd, packages_only = config_seat(tmp_path, seat, home=tmp_path / "home")
    target = str(ctx.HOME / "r")
    ctx.ports.files.ensure_folder(target)
    ctx.ports.git.init(target)
    ctx.ports.git.set_config(target, "alias.zap", "status")
    check_config_write((ctx, cwd, packages_only), command, refused)


@pytest.mark.parametrize("folder,command", [
    pytest.param("dir(1)", "git -C 'dir(1)' apply p.diff", id="literal-parentheses-git-apply-designer"),
    pytest.param("issue#3", "patch -d 'issue#3' -p1 -i p.diff", id="literal-hash-patch-designer"),
])
def test_literal_folders(tmp_path, folder, command):
    ctx, cwd, packages_only = config_seat(tmp_path, "designer", real_files=True, home=tmp_path / "home")
    target = Path(cwd) / folder
    target.mkdir()
    subprocess.run(["git", "init", "-q", str(target)], check=True)
    ports = LocalPorts(dict(os.environ, **ctx.env))
    ctx.ports.git = ports.git
    ctx.ports.guarded = ports.guarded
    diff = "--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n"
    (target / "p.diff").write_text(diff)
    (Path(cwd) / "p.diff").write_text(diff)
    check_config_write((ctx, cwd, packages_only), command, False)
