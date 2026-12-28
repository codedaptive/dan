# codechi:test zut
import pytest

from dan.hooks.zone_guard.unplaced_word import unplaced_word


@pytest.mark.parametrize("word,expected", [
    pytest.param("~/r(x", True, id="tilde-open-parenthesis"),
    pytest.param("~/r)", True, id="tilde-close-parenthesis"),
    pytest.param("~/r^x", True, id="tilde-caret"),
    pytest.param("~/r#", True, id="tilde-hash"),
    pytest.param("dir(1)", False, id="literal-parentheses"),
    pytest.param("a)b", False, id="literal-close-parenthesis"),
    pytest.param("a^b", False, id="literal-caret"),
    pytest.param("issue#3", False, id="literal-hash"),
    pytest.param("~/r", False, id="tilde-path"),
    pytest.param("~", False, id="tilde-home"),
])
def test_unplaced_word(word, expected):
    assert unplaced_word(word) is expected
