# codechi:test zut
import pytest

from dan.paths.local_binary import local_binary
from dan.paths.wuji import ccwuji_binary


@pytest.mark.parametrize("name,expand,existing,expected", [
    pytest.param("ccwko", lambda path: path.replace("~", "/home/user"),
                 {"/home/user/.local/bin/ccwko"}, "/home/user/.local/bin/ccwko", id="ccwko-installed"),
    pytest.param("ccwko", lambda path: path.replace("~", "/home/user"),
                 set(), "ccwko", id="ccwko-absent"),
    pytest.param("ccwko", lambda path: path.replace("~", "home/user"),
                 {"home/user/.local/bin/ccwko"}, "ccwko", id="ccwko-relative"),
    pytest.param("ccwuji", lambda path: path.replace("~", "/home/user"),
                 {"/home/user/.local/bin/ccwuji"}, "/home/user/.local/bin/ccwuji", id="ccwuji-installed"),
    pytest.param("ccwuji", lambda path: path.replace("~", "/home/user"),
                 set(), "ccwuji", id="ccwuji-absent"),
    pytest.param("ccwuji", lambda path: path.replace("~", "home/user"),
                 {"home/user/.local/bin/ccwuji"}, "ccwuji", id="ccwuji-relative"),
])
def test_local_binary(name, expand, existing, expected):
    assert local_binary(expand, existing.__contains__, name) == expected
    if name == "ccwuji":
        assert ccwuji_binary(expand, existing.__contains__) == expected
