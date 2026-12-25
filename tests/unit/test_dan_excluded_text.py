# codechi:test zut
import pytest

from dan.paths.excluded_text import excluded_text


@pytest.mark.parametrize(
    "text, lines, mark, expected",
    [
        pytest.param("", ["/a"], None, "/a\n", id="empty"),
        pytest.param("/a\n", ["/a"], None, None, id="already-present"),
        pytest.param("/a\n", ["/a", "/b", "/c"], None, "/a\n/b\n/c\n", id="some-missing"),
        pytest.param("", ["/a", "/a", "/b", "/a"], None, "/a\n/b\n", id="duplicates"),
        pytest.param("existing", ["/a"], None, "existing\n/a\n", id="no-final-newline"),
        pytest.param("", ["/a"], "m", "# m\n/a\n", id="new-mark"),
        pytest.param("# m\n/old\n", ["/a"], "m", "# m\n/old\n/a\n", id="existing-mark"),
        pytest.param("/a\n", ["/a"], "m", None, id="mark-nothing-added"),
        pytest.param("/ab\n", ["/a"], None, "/ab\n/a\n", id="substring"),
    ],
)
def test_excluded_text(text, lines, mark, expected):
    assert excluded_text(text, iter(lines), mark) == expected
