# codechi:test rit
import pytest


@pytest.mark.parametrize("session,command,refused,token", [
    pytest.param("lane", 'f() { git zz; }; eval "export GIT_CONFIG_GLOBAL=g.cfg"; f', True, "GIT_CONFIG_GLOBAL", id="r5-function-eval-export"),
    pytest.param("lane", "f() { git zz; }; GIT_CONFIG_GLOBAL=g.cfg f", True, "GIT_CONFIG_GLOBAL", id="r5-function-prefix"),
    pytest.param("lane", "f() { git zz; }; set -a; GIT_CONFIG_GLOBAL=g.cfg; f", True, "GIT_CONFIG_GLOBAL", id="r5-function-allexport"),
    pytest.param("lane", 'sh -c \'f() { git zz; }; eval "export GIT_CONFIG_GLOBAL=g.cfg"; f\'', True, "GIT_CONFIG_GLOBAL", id="r5-shell-function-eval-export"),
    pytest.param("lane", 'trap \'git zz\' EXIT; eval "export GIT_CONFIG_GLOBAL=g.cfg"', True, "GIT_CONFIG_GLOBAL", id="r5-trap-eval-export"),
    pytest.param("lane", 'V=GIT_CONFIG_GLOBAL; export "$V=g.cfg"; git zz', True, "GIT_CONFIG_GLOBAL", id="r5-dynamic-export"),
    pytest.param("lane", ". ./pre.sh; git zz", False, None, id="r5-source-unknown"),
    pytest.param("lane", "HOME=/tmp/x; git zz", True, "HOME", id="r5-home-assignment"),
    pytest.param("lane", "read HOME < f; git zz", True, "HOME", id="r5-home-read"),
    pytest.param("lane", 'eval "echo $X"; git zz', True, "GIT_CONFIG_GLOBAL", id="r5-eval-unknown"),
    pytest.param("lane", ". ./pre.sh; git status", False, None, id="r5-source-builtin"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL=g.cfg git status", True, "GIT_CONFIG_GLOBAL", id="r5-global-builtin"),
    pytest.param("lane", "export XDG_CONFIG_HOME=/tmp/x; git log", True, "XDG_CONFIG_HOME", id="r5-xdg-export-builtin"),
    pytest.param("lane", "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=include.path GIT_CONFIG_VALUE_0=f git status", True, "include.path", id="r5-env-include-builtin"),
    pytest.param("lane", "git -c alias.zz='-c include.path=f status' zz", True, "include.path", id="r5-alias-include-builtin"),
    pytest.param("lane", 'eval "echo hi"; git zz', False, None, id="r5-allow-eval-literal"),
    pytest.param("lane", "export FOO=bar; git zz", False, None, id="r5-allow-unrelated-export"),
    pytest.param("lane", "GIT_CONFIG_GLOBAL+=g.cfg git zz", True, "GIT_CONFIG_GLOBAL", id="r5r-append-prefix"),
    pytest.param("lane", "export GIT_CONFIG_GLOBAL+=g.cfg; git zz", True, "GIT_CONFIG_GLOBAL", id="r5r-append-export"),
    pytest.param("lane", 'V=GIT_CONFIG_GLOBAL; set -a; read "$V" <<< g.cfg; git zz', True, "GIT_CONFIG_GLOBAL", id="r5r-dynamic-read"),
    pytest.param("lane", 'X=\'; export GIT_CONFIG_GLOBAL=/evil\'; export GIT_CONFIG_GLOBAL=g.cfg; frob "echo $X; git zz"', True, "GIT_CONFIG_GLOBAL", id="r5-reparsed-mark-after-export"),
])
def test_git_ref_moves_r5(check_pretool, session, command, refused, token):
    check_pretool(session, command, refused, token, True)
