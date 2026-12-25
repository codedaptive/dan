from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.seat_record import FakeSeatRecord
from dan.fakes.terminals import FakeTerminals
from dan.model.seat_run import SeatRun
from dan.model.terminal_core import TerminalCore
from dan.ports.session import ContinuePorts


@pytest.fixture
def continue_ports() -> ContinuePorts:
    clock = FakeClock()
    terminals = FakeTerminals(TerminalCore("0.1.23", 1))
    records = {"team": FakeSeatRecord([
        SeatRun("t1", "frey", 1.0, None, "mail", ended_at=2.0, exit_code=0),
        SeatRun("t2", "frey", 3.0, "t1", "restart"),
    ])}
    return ContinuePorts(
        files=FakeFiles(clock=clock),
        clock=clock,
        home=Path("/home"),
        state=Path("/state"),
        log=Path("/log"),
        session="frey",
        plain=lambda text: text,
        prompt="",
        draft=lambda *args: None,
        open_team=lambda *args: None,
        open_panes=lambda *args: None,
        identity_refused=lambda *args: None,
        open_terminals=lambda env: terminals,
        open_seat_record=records.__getitem__,
    )
