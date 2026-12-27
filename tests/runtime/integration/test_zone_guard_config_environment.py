# codechi:test zit
import pytest

from zone_guard_config_seats import check_config_write, config_seat


@pytest.mark.parametrize("seat,command,refused", [
    pytest.param("kong", 'export GIT_CONFIG_GLOBAL="a\nb"; git status', "GIT_CONFIG_GLOBAL",
                 id="kong-export-config-quoted-newline"),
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
                 "include.path", id="designer-environment-include"),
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
    pytest.param("kong", "export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include. GIT_CONFIG_VALUE_0=f; GIT_CONFIG_KEY_0+=path; git status",
                 "include.path", id="kong-append-include-key"),
    *[
        pytest.param(seat, "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include. GIT_CONFIG_KEY_0+=path GIT_CONFIG_VALUE_0=f git status",
                     refused, id=f"prefix-append-include-{seat}")
        for seat, refused in (("kong", "include.path"), ("docs", "include.path"),
                              ("zoned", "include.path"), ("designer", "include.path"))
    ],
    pytest.param("zoned", "GIT_CONFIG_GLOBAL+=/tmp/g git status", "GIT_CONFIG_GLOBAL",
                 id="prefix-append-global-zoned"),
    pytest.param("kong", "GIT_CONFIG_KEY_0=inc; GIT_CONFIG_KEY_0+=x GIT_CONFIG_KEY_0=include.path GIT_CONFIG_COUNT=1 "
                 "GIT_CONFIG_VALUE_0=f git status", "include.path", id="prefix-append-then-set-kong"),
    pytest.param("kong", 'V=GIT_CONFIG_GLOBAL; read "$V" <<< g.cfg; git status', "GIT_CONFIG_GLOBAL", id="r5r-kong-dynamic-read"),
    pytest.param("kong", 'eval "echo hi"; git status', False, id="r5-kong-allow-eval-literal"),
])
def test_config_write_environment(tmp_path, seat, command, refused):
    check_config_write(config_seat(tmp_path, seat), command, refused)
