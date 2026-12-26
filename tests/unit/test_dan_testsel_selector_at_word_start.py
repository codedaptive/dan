# codechi:test zut
import string

import pytest

from dan.testsel.selector_at_word_start import selector_at_word_start


@pytest.mark.parametrize(
    ("text", "selector", "expected"),
    [
        pytest.param("rit_foo", "rit_", True, id="start"),
        pytest.param("(rit_foo)", "rit_", True, id="after-parenthesis"),
        pytest.param("ritXname", "rit.name", False, id="metacharacter-not-wildcard"),
        pytest.param("inherit_rit_x rit_y", "rit_", True, id="later-occurrence"),
        pytest.param("other", "rit_", False, id="absent"),
        pytest.param("RIT_x", "rit_", False, id="case"),
        pytest.param("a/rit_b", "rit_", True, id="after-slash"),
        *[pytest.param(char + "rit_x", "rit_", False, id=f"word-prefix-{char}")
          for char in string.ascii_letters + string.digits + "_"],
        *[pytest.param(char + "rit_x", "rit_", True, id=f"non-word-prefix-{char!r}") for char in " /:-.[]\n\té中"],
        *[pytest.param(selector, selector, True, id=f"literal-{selector}")
          for selector in ["rit_", ".", "a+b", "[x]", "(x)", "\\", "*?"]],
    ],
)
def test_selector_at_word_start(text, selector, expected):
    assert selector_at_word_start(text, selector) is expected
