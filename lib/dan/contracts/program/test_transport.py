from collections.abc import Callable

import pytest

from dan.fakes.seat_record import FakeSeatRecord
from dan.model.seat_run import SeatRun
from dan.ports.terminals import Terminals
from dan.seat.terminals_transport import TerminalsTransport


@pytest.fixture
def seat_transport(hc_core: Terminals) -> Callable[[str, list[SeatRun]], TerminalsTransport]:
    return lambda team, runs: TerminalsTransport(hc_core, team, FakeSeatRecord(runs))
