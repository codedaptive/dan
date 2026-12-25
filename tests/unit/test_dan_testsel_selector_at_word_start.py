# codechi:test zut
import pytest

from dan.testsel.selector_at_word_start import selector_at_word_start


@pytest.mark.parametrize(
    "case,text,selector,expected",
    [
        ("function-name", "def rit_a():", "rit_", True),
        ("inside-word", "def inherit_a():", "rit_", False),
        ("after-underscore", "x_rit_a", "rit_", False),
        ("after-digit", "9rit_", "rit_", False),
        ("text-start", "rit_", "rit_", True),
        ("after-space", " rit_", "rit_", True),
        ("after-dot", ".rit_", "rit_", True),
        ("later-word-start", "inherit_x rit_y", "rit_", True),
        ("absent", "nothing here", "rit_", False),
        ("literal-dot-no-match", "axb", "a.b", False),
        ("literal-dot-match", " a.b", "a.b", True),
        ("empty-text", "", "rit_", False),
    ],
)
def test_selector_at_word_start(case, text, selector, expected):
    assert selector_at_word_start(text, selector) is expected, case
