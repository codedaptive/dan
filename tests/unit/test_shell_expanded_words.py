# codechi:test zut
import pytest

from dan.hooks.words.expanded_words import expanded_words


@pytest.mark.parametrize("words,expected,calls_expected", [
    pytest.param(["read", "a{b,c}", "d{1..2}"], [["read", "ab", "ac", "d1", "d2"]], [], id="ordered-expansions"),
    pytest.param(["declare", "{-n,}", "r=X"], [["declare", "-n", "r=X"], ["declare", "-n", "", "r=X"]],
                 [], id="empty-brace-two-readings"),
    pytest.param(["read", "-d", "{,PS4}"], [["read", "-d", "PS4"], ["read", "-d", "", "PS4"]],
                 [], id="empty-brace-read-delimiter"),
    pytest.param(["echo", ""], [["echo", ""]], [], id="keep-empty-input"),
    pytest.param(["read", "a{b,c}", "x{1..300}"], [["read", "ab", "ac", "x{1..300}"]],
                 [["read", "ab", "ac"]], id="over-limit"),
])
def test_expanded_words(words, expected, calls_expected):
    calls = []
    result = expanded_words(words, lambda expanded: calls.append(expanded.copy()))
    assert result == expected
    assert calls == calls_expected
