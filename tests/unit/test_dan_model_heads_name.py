# codechi:test zut
import pytest

from dan.model.heads_name import heads_name


@pytest.mark.parametrize("value, expected", [
    pytest.param("none", None, id="disabled"),
    pytest.param(None, "origin", id="none-default"),
    pytest.param("", "origin", id="empty-default"),
    pytest.param("upstream", "upstream", id="remote-name"),
    pytest.param("https://user:pw@github.com/o/r.git", "https://github.com/o/r.git", id="credentials"),
])
def test_heads_name(value, expected):
    assert heads_name(value) == expected
