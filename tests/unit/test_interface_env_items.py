"""Shell environment reads exclude names assigned before their use."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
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
])
def test_env_items(text, expected):
    assert env_items(tree=None, shell_text=text) == expected
