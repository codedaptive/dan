from collections.abc import Callable

import pytest

from dan.ports.terminals import Terminals
from dan.seat.terminals_transport import TerminalsTransport


@pytest.fixture
def seat_transport(hc_core: Terminals) -> Callable[[str], TerminalsTransport]:
    return lambda team: TerminalsTransport(hc_core, team)
