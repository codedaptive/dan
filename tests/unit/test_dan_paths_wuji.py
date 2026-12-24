# codechi:test zut
import pytest

from dan.paths.wuji import CCWUJI_INSTALL, ccwuji_binary


@pytest.mark.parametrize(
    ("home", "exists", "expected"),
    [
        pytest.param("/home/u", lambda p: p == "/home/u/.local/bin/ccwuji", "/home/u/.local/bin/ccwuji", id="installed"),
        pytest.param("/home/u", lambda p: False, "ccwuji", id="missing"),
        pytest.param("home/u", lambda p: True, "ccwuji", id="relative-home"),
    ],
)
def test_ccwuji_binary(home, exists, expected):
    expand = lambda p: home + p[1:] if p.startswith("~") else p
    assert ccwuji_binary(expand, exists) == expected
    assert CCWUJI_INSTALL == ".local/bin/ccwuji"
