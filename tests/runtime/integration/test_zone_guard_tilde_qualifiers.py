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
            ("designer", False),
            ("zoned", ("`HOME`", "a lane may not point git at a config file")),
        )
        for name, prefix in (("assignment", "HOME=/x;"), ("export", "export HOME=/x;"))
    ],
    *[
        pytest.param("designer", f"{prefix} git -C ~/r zap", False,
                     id=f"home-{name}-designer")
        for name, prefix in (("prefix", "HOME=/x"), ("env", "env HOME=/x"))
    ],
    *[
        pytest.param("designer", f"{prefix} git -C ~/r zap",
                     "GIT:git `zap` with `HOME` set from `$`, a backtick or `~`: "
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
    *[
        pytest.param(seat, f"source f; git -C {quote}{word}{quote} status",
                     f"GIT:git -C `{word}` with a source on the line: the sourced file can set HOME, "
                     f"so the guard cannot tell which folder `{word}` is; write the folder out in place of `~`",
                     id=f"sourced-home-{form}-{quoting}-{seat}")
        for seat in ("orc", "designer")
        for form, word in (("default", "${HOME:-x}/r"), ("suffix", "${HOME%/}/r"),
                           ("prefix", "${HOME#/}/r"), ("alternate", "${HOME:+/x}/r"),
                           ("replace", "${HOME/a/b}/r"), ("nested", "${X:-$HOME}/r"))
        for quoting, quote in (("plain", ""), ("quoted", '"'))
    ],
    *(pytest.param(seat, "source f; git -C ${HOME_X}/r status", expected,
                   id=f"sourced-home-control-plain-{seat}")
      for seat, expected in (("orc", _REDIRECTED_CONFIG), ("designer", False))),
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


@pytest.mark.parametrize("command,session_alias,other_alias,global_alias,refused", [
    pytest.param("HOME={other}; git zap", "status", None, True, "an ssh -F file", id="line-home-global"),
    pytest.param("export HOME={other}; git zap", "status", None, True, "an ssh -F file", id="line-home-global-export"),
    pytest.param("HOME={other}; git -C ~/r zap", "status", "!ssh -F cfg host", False, "an ssh -F file",
                 id="line-home-local"),
    pytest.param("(HOME={other}); git -C ~/r zap", "!ssh -F cfg host", None, False, "an ssh -F file",
                 id="line-home-subprocess-session"),
    pytest.param("HOME={other}; git -C ~/r zap", "status", "status", False, False, id="line-home-local-control"),
    pytest.param("HOME={other}; git -C ~/r zap; HOME=/b", "status", None, True, "`HOME`",
                 id="line-home-later-different"),
    pytest.param("HOME={other}; if true; then HOME=/b; fi; git -C ~/r zap", "status", None, True, "`HOME`",
                 id="line-home-conditional-different"),
    pytest.param("HOME={other}; (HOME=/b); git -C ~/r zap", "status", None, True, "`HOME`",
                 id="line-home-subshell-different"),
    pytest.param("HOME={other}; eval 'HOME=/b'; git -C ~/r zap", "status", None, True, "`HOME`",
                 id="line-home-eval-different"),
    pytest.param("HOME=~/b; git -C ~/r zap; HOME=/a", "status", None, False, "`HOME`",
                 id="line-home-tilde-later-different"),
    pytest.param("HOME={other} bash -c 'git -C ~/r zap'", "status", "!ssh -F cfg host", False,
                 "an ssh -F file", id="line-home-prefix-bash-local"),
    pytest.param("env HOME={other} sh -c 'git -C ~/r zap'", "status", "!ssh -F cfg host", False,
                 "an ssh -F file", id="line-home-env-sh-local"),
    pytest.param("HOME=$x; git zap", "status", None, False, "`HOME`", id="line-home-dynamic-pin"),
    pytest.param("HOME=$x; git -C {other}/r zap", "status", "status", False, "`HOME`",
                 id="line-home-dynamic-folder-pin"),
    pytest.param("HOME=~/b; git -C {other}/r zap", "status", "status", False, "`HOME`",
                 id="line-home-tilde-value-folder-pin"),
    pytest.param("HOME={other}; git -C ~/r zap; HOME={other}", "status", "status", False, False,
                 id="line-home-later-same-control"),
])
def test_line_home_alias(tmp_path, command, session_alias, other_alias, global_alias, refused):
    ctx, cwd, packages_only = config_seat(tmp_path, "designer", real_files=True, home=tmp_path / "home")
    ports = LocalPorts(dict(os.environ, **ctx.env))
    ctx.ports.git = ports.git
    ctx.ports.guarded = ports.guarded
    other = tmp_path / "other"
    other.mkdir()
    if global_alias:
        (other / ".gitconfig").write_text('[alias]\n\tzap = !ssh -F cfg host\n')
    for target, alias in ((ctx.HOME / "r", session_alias), (other / "r", other_alias)):
        if alias is not None:
            target.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            ctx.ports.git.set_config(str(target), "alias.zap", alias)
    check_config_write((ctx, cwd, packages_only), command.format(other=other), refused)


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
