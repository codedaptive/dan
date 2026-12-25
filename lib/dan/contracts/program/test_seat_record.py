from collections.abc import Callable

import pytest

from dan.fakes.seat_record import FakeSeatRecord
from dan.model.seat_run import SeatRun
from dan.ports.seat_record import SeatRecord


@pytest.fixture(params=["memory"])
def seat_record(request) -> Callable[[list[SeatRun]], SeatRecord]:
    return lambda runs: FakeSeatRecord(runs)
