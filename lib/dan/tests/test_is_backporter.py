# codechi:test zut
import pytest

from dan.model.is_backporter import is_backporter


@pytest.mark.parametrize(
    "key,row,expected",
    [
        pytest.param("seat", {"role": "backporter"}, True, id="role-lowercase"),
        pytest.param("seat", {"role": "Backporter"}, True, id="role-mixed-case"),
        pytest.param("Backporter", {}, True, id="key-backporter"),
        pytest.param("kong", {}, False, id="key-other"),
        pytest.param("Backporter", {"role": "designer"}, False, id="explicit-role-wins"),
    ],
)
def test_is_backporter(key, row, expected):
    assert is_backporter(key, row) is expected
