# codechi:test zut

import pytest

from dan.hooks.words.command_words import command_words


@pytest.mark.parametrize("words, expected", [
    (["VAR=x", "OTHER=y", "git", "A=b"], ({"VAR": "x", "OTHER": "y"}, ["git", "A=b"], None, [])),
    (["VAR=x", "/bin/a=b", "arg"], ({"VAR": "x"}, ["/bin/a=b", "arg"], None, [])),
    (["A=1", "B=2"], ({"A": "1", "B": "2"}, [], None, [])),
    ([], ({}, [], None, [])),
])
def test_command_words(words, expected):
    assert command_words(words) == expected
