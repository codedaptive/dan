# codechi:test zut
import pytest


@pytest.mark.parametrize("row, expected", [
    ({"agent": "director"}, True),
    ({"role": "Designer", "agent": "director"}, True),
    ({"agent": "helper"}, False),
    ({"role": "director"}, False),
], ids=["director", "director-with-role", "helper", "role-only"])
def test_is_director(row, expected):
    from dan.runtime.is_director import is_director

    assert is_director(row) is expected
