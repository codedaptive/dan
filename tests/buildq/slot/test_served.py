# codechi:test zut
import pytest


@pytest.mark.parametrize("code,expected", [("unknown", 1), (None, 1), (-15, -15), (7, 7)])
def test_served_code(code, expected):
    from dan.buildq.slot.served import Served

    assert Served(code).code == expected
