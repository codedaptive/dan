# codechi:test zut
import pytest

from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.record_end import record_end
from dan.scheduler.record_start import record_start


@pytest.mark.parametrize(
    "state,expected",
    [
        pytest.param("empty", None, id="no-run"),
        pytest.param("live", "t1", id="live-run"),
        pytest.param("ended", None, id="ended-run"),
    ],
)
def test_recorded_address(state, expected):
    rec = {}
    if state != "empty":
        record_start(rec, "t1", 10.0, "mail", None)
    if state == "ended":
        record_end(rec, 20.0, 0)
    assert recorded_address(rec) == expected
