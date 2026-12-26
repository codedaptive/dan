# codechi:test zut
import pytest

from dan.manifest.is_director import is_director


@pytest.mark.parametrize("row,expected", [
    pytest.param({"agent": "director"}, True, id="director"),
    pytest.param({"agent": "orc"}, False, id="orc"),
    pytest.param({}, False, id="missing-agent"),
])
def test_is_director(row, expected):
    assert is_director(row) is expected
