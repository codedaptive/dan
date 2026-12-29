# codechi:test zut
import pytest

from dan.timefmt.floor_tenths import floor_tenths


@pytest.mark.parametrize("value,expected", [
    pytest.param(1.29, 1.2, id="floor-1.29"),
    pytest.param(1.30, 1.3, id="exact-1.30"),
    pytest.param(0.05, 0.0, id="floor-0.05"),
    pytest.param(1.99, 1.9, id="floor-1.99"),
    pytest.param(3.9999999999999996, 4.0, id="computed-4.0"),
    pytest.param(2.3 - 1.0, 1.3, id="computed-1.3"),
])
def test_floor_tenths(value, expected):
    assert floor_tenths(value) == expected
