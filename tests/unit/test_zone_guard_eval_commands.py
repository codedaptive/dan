# codechi:test zut
import pytest

from dan.hooks.zone_guard.eval_commands import eval_commands


@pytest.mark.parametrize("words,literal,expected", [
    pytest.param(["eval", "echo 'unclosed"], frozenset(), None, id="unclosed-quote"),
    pytest.param(["eval", "echo", "$X"], frozenset(), None, id="expanding-argument"),
    pytest.param(["eval", "git status"], frozenset(), ([["git", "status"]], frozenset()), id="readable"),
    pytest.param(["eval", "--", "git", "status"], frozenset(), ([["git", "status"]], frozenset()), id="dash-prefix"),
])
def test_eval_commands(words, literal, expected):
    assert eval_commands(words, literal) == expected
