# codechi:test zut
import pytest

from dan.paths.local_binary import local_binary
from dan.paths.wuji import ccwuji_binary


@pytest.mark.parametrize("name,expand,expected", [
    pytest.param("ccwko", lambda path: path.replace("~", "/home/user"), "/home/user/.local/bin/ccwko", id="ccwko-absolute"),
    pytest.param("ccwko", lambda path: path.replace("~", "home/user"), "ccwko", id="ccwko-relative"),
    pytest.param("ccwuji", lambda path: path.replace("~", "/home/user"), "/home/user/.local/bin/ccwuji", id="ccwuji-absolute"),
    pytest.param("ccwuji", lambda path: path.replace("~", "home/user"), "ccwuji", id="ccwuji-relative"),
])
def test_local_binary(name, expand, expected):
    assert local_binary(expand, name) == expected
    if name == "ccwuji":
        assert ccwuji_binary(expand) == expected
