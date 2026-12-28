# codechi:test zut
import shlex

import pytest

from dan.hooks.words.wrapper_options import wrapper_options
from dan.hooks.zone_guard.parallel_command import parallel_command
from dan.hooks.zone_guard.parallel_no_value_letters import PARALLEL_NO_VALUE_LETTERS
from dan.hooks.zone_guard.parallel_options import LONGS, OPTIONAL, VALUED


@pytest.mark.parametrize("rest,expected", [
    pytest.param("'echo {= s/a/@/ =}' ::: a", ["echo $RUNNER_INPUT"], id="perl-bare-at"),
    pytest.param(r"'echo {= s/a/x\$/ =}' ::: a", ["echo $RUNNER_INPUT"], id="perl-escaped-trailing-dollar"),
    pytest.param("'echo {= s/a/x$/ =}' ::: a", ["echo $RUNNER_INPUT"], id="perl-trailing-dollar"),
    pytest.param(r"'echo {= s/a/\$b/ =}' ::: a", ["echo $RUNNER_INPUT"], id="perl-escaped-dollar-variable"),
    pytest.param(r"'echo {= s/a/\\$b/ =}' ::: a", None, id="perl-escaped-backslash-live-variable"),
    pytest.param("--plus 'echo {%a b}' ::: a", None, id="plus-unknown-spaced-form"),
    pytest.param("--plus 'echo {a,b}' ::: a", None, id="plus-unknown-comma-form"),
    pytest.param("--plus 'echo ${x}' ::: a", ["echo ${x} a"], id="plus-shell-expansion"),
    pytest.param("--plus '{ echo a; }' ::: a", ["{ echo a; } a"], id="plus-shell-group"),
    pytest.param("'echo {%a b}' ::: a", ["echo {%a b} a"], id="without-plus-unknown-braces"),
    pytest.param("--rpl '{g} s/a/b/' 'echo {g}' ::: a", ["echo $RUNNER_INPUT"], id="rpl-braced-word-tag"),
])
def test_parallel_command(rest, expected):
    args = shlex.split(rest)
    i, opts = wrapper_options(args, 0, VALUED, OPTIONAL, LONGS, PARALLEL_NO_VALUE_LETTERS)
    assert parallel_command(args, i, opts, False) == expected
