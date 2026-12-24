# codechi:test zut
import pytest

from dan.model.lock_take_time import lock_take_time


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("1000.5\n", 1000.5, id="take-time"),
        pytest.param("  42\n", 42.0, id="padded-int"),
        pytest.param("", None, id="empty"),
        pytest.param("not a time\n", None, id="garbage"),
        pytest.param("inf\n", None, id="inf"),
        pytest.param("-inf\n", None, id="minus-inf"),
        pytest.param("nan\n", None, id="nan"),
    ],
)
def test_lock_take_time(text, expected):
    assert lock_take_time(text) == expected
