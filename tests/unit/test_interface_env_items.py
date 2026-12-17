# codechi:test rit
"""Environment and runtime dependency extraction for the interface inventory."""
import ast

import pytest

from interface.env_items import env_items


@pytest.mark.parametrize("text, expected", [
    pytest.param('echo "$HOME"\n', {"HOME"}, id="plain-read"),
    pytest.param('X=1\necho "$X"\n', set(), id="local-assign"),
    pytest.param('echo "$X"\nX=1\n', {"X"}, id="read-before-assign"),
    pytest.param('X=${X:-default}\necho "$X"\n', {"X"}, id="self-default"),
    pytest.param('export X=1\necho "$X"\n', set(), id="export-assign"),
    pytest.param(
        'f() {\n  local A\n  readonly B=2\n  declare -r C=3\n  A=1\n  echo "$A $B ${C}"\n}\n',
        set(), id="local-readonly-declare",
    ),
    pytest.param('for X in a b; do echo "$X"; done\n', set(), id="for-loop"),
    pytest.param('read -r X Y\necho "$X $Y"\n', set(), id="read-builtin"),
    pytest.param('A=1 B=$C\necho "$A $B"\n', {"C"}, id="assign-from-env"),
    pytest.param('# MODE=block flips it\necho "$MODE"\n', {"MODE"}, id="comment-is-not-assign"),
    pytest.param('echo "MODE=block"\necho "$MODE"\n', {"MODE"}, id="quoted-is-not-assign"),
    pytest.param('x=1\necho "$x $PATH"\n', {"PATH"}, id="lowercase-ignored"),
    pytest.param('CODETEAM_X=1 cmd\necho "$CODETEAM_X"\n', {"CODETEAM_X"}, id="prefix-assign-is-not-local"),
    pytest.param('make CODETEAM_Y=1\necho "$CODETEAM_Y"\n', {"CODETEAM_Y"}, id="make-arg-is-not-local"),
    pytest.param('readonly X\necho "$X"\n', {"X"}, id="bare-readonly"),
    pytest.param('declare X\necho "$X"\n', {"X"}, id="bare-declare"),
    pytest.param('cat <<EOF\n$X\nEOF\n', {"X"}, id="heredoc-unquoted-reads"),
    pytest.param("cat <<'EOF'\n$X\nEOF\n", set(), id="heredoc-single-quoted"),
    pytest.param('cat <<"EOF"\n$X\nEOF\n', set(), id="heredoc-double-quoted"),
    pytest.param('cat <<\\EOF\n$X\nEOF\n', set(), id="heredoc-backslash-quoted"),
    pytest.param('cat <<EOF\nY=1\nEOF\necho "$Y"\n', {"Y"}, id="heredoc-body-is-not-assign"),
    pytest.param('f() {\n  local X\n}\ng() {\n  echo "$X"\n}\n', {"X"}, id="local-is-function-scoped"),
    pytest.param('case "$1" in\n  a) F="x y" ;;\nesac\necho "$F"\n', set(), id="case-arm-assign"),
    pytest.param('E=(--a=1 --b)\necho "${E[@]}"\n', set(), id="array-assign"),
])
def test_env_items(text, expected):
    assert env_items(tree=None, shell_text=text) == expected


def test_session_environment_keys():
    tree = ast.parse("""
ports.env.get("CT_EXIT_WAIT")
self.ports.env["BASH_DEFAULT_TIMEOUT_MS"]
config.env.get("other")
""")
    assert env_items(tree, None) == {"CT_EXIT_WAIT", "BASH_DEFAULT_TIMEOUT_MS"}


def test_session_landing_dependency():
    from interface.loaded_modules import loaded_modules
    from interface.path_load_items import path_load_items

    tree = ast.parse("land = self.ports.land_module()\nland.append_findings()\nland.g1_outside_walls()")
    entry = "bin/codeteam-land"
    modules = loaded_modules("lib/dan/runtime/planning.py", tree, {entry})
    assert path_load_items(tree, modules) == {
        (entry, "codeteam-land.append_findings"), (entry, "codeteam-land.g1_outside_walls")}
    assert loaded_modules("other.py", tree, {entry}) == {}
