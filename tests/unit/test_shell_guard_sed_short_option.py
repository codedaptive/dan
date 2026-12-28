# codechi:test zut
import pytest

from dan.hooks.words.sed_short_option import sed_short_option


@pytest.mark.parametrize(
    ("cmd", "word", "following", "expected"),
    [
        pytest.param("gsed", "-l", "x", ("l", "x", True), id="gsed-l-next-text"),
        pytest.param("gsed", "-lI", None, ("l", "I", False), id="gsed-l-attached-I"),
        pytest.param("gsed", "-l", "-I", ("l", "-I", True), id="gsed-l-next-I"),
        pytest.param("gsed", "-lx", None, ("l", "x", False), id="gsed-l-attached-text"),
        pytest.param("gsed", "-l", "5", ("l", "5", True), id="gsed-l-next-digits"),
        pytest.param("gsed", "-I", "f", ("I", "", False), id="gsed-I-next-text"),
        pytest.param("gsed", "-i", "", ("i", "", True), id="gsed-i-next-empty"),
        pytest.param("sed", "-l", "x", None, id="sed-l-next-text"),
        pytest.param("sed", "-l", "5", ("l", "5", True), id="sed-l-next-digits"),
        pytest.param("sed", "-li", "", ("i", "", True), id="sed-l-then-i"),
        pytest.param("sed", "-x", None, ("unknown", "-x", False), id="sed-unknown"),
        pytest.param("gsed", "-a", None, ("unknown", "-a", False), id="gsed-unknown"),
        pytest.param("sed", "-n", "x", None, id="sed-n-next-text"),
    ],
)
def test_sed_short_option(cmd, word, following, expected):
    assert sed_short_option(cmd, word, following) == expected
