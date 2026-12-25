# codechi:test zit
import pytest

from dan.model.seat_run import SeatRun
from dan.ports.seat_record import SeatRecord


@pytest.mark.parametrize(
    "runs, expected",
    [
        pytest.param([], None, id="no-run"),
        pytest.param([SeatRun("t1", "frey", 1.0, None, "mail")], "t1", id="live-first"),
        pytest.param(
            [SeatRun("t1", "frey", 1.0, None, "mail", ended_at=2.0, exit_code=0),
             SeatRun("t2", "frey", 3.0, "t1", "restart")],
            "t2", id="live-second",
        ),
        pytest.param(
            [SeatRun("t1", "frey", 1.0, None, "mail"),
             SeatRun("t2", "frey", 2.0, "t1", "restart", ended_at=3.0, exit_code=0)],
            None, id="ended-exit-zero",
        ),
        pytest.param(
            [SeatRun("t1", "frey", 1.0, None, "mail"),
             SeatRun("t2", "frey", 2.0, "t1", "recovery", ended_at=3.0, exit_code=None)],
            None, id="ended-lost",
        ),
        pytest.param([SeatRun("t1", "simms", 1.0, None, "mail")], None, id="other-seat"),
    ],
)
def test_live_address(seat_record, runs, expected):
    record: SeatRecord = seat_record(runs)
    assert record.live_address("frey") == expected
