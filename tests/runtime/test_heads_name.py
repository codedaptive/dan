# codechi:test zut
import pytest

from dan.runtime.heads_name import heads_name


@pytest.mark.parametrize("remote,expected", [
    pytest.param(None, "origin", id="none-default"),
    pytest.param("", "origin", id="empty"),
    pytest.param("origin", "origin", id="origin"),
    pytest.param("https://host/o/r.git", "https://host/o/r.git", id="url"),
    pytest.param("https://user:tok@host/o/r.git", "https://host/o/r.git", id="credentials"),
    pytest.param("none", None, id="disabled"),
    pytest.param(" none ", None, id="disabled-padded"),
    pytest.param("/srv/heads.git", None, id="absolute-path"),
    pytest.param("./x", None, id="relative-path"),
    pytest.param("../x", None, id="parent-path"),
])
def test_heads_name(remote, expected):
    assert heads_name(remote) == expected
