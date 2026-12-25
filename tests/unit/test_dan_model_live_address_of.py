# codechi:test zut
import pytest

from dan.model.live_address_of import live_address_of
from dan.model.seat_run import SeatRun


@pytest.mark.parametrize(
    "runs, expected",
    [
        pytest.param([], None, id="empty"),
        pytest.param([SeatRun("first", "frey", 1.0, None, "mail")], "first", id="one-live"),
        pytest.param(
            [SeatRun("first", "frey", 1.0, None, "mail", ended_at=2.0, exit_code=0),
             SeatRun("second", "frey", 3.0, "first", "restart")],
            "second", id="ended-then-live",
        ),
        pytest.param(
            [SeatRun("first", "frey", 1.0, None, "mail"),
             SeatRun("second", "frey", 3.0, "first", "restart", ended_at=4.0, exit_code=0)],
            None, id="live-then-ended",
        ),
        pytest.param(
            [SeatRun("first", "frey", 1.0, None, "mail"),
             SeatRun("second", "frey", 3.0, "first", "restart", ended_at=4.0, exit_code=None)],
            None, id="last-lost",
        ),
    ],
)
def test_live_address_of(runs, expected):
    assert live_address_of(runs) == expected
