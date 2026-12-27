from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.seat_record import FakeSeatRecord
from dan.fakes.terminals import FakeTerminals
from dan.model.seat_run import SeatRun
from dan.model.terminal_core import TerminalCore
from dan.team.team import Team
from dan.testing.team import team_inputs


@pytest.fixture
def continue_team(tmp_path) -> Team:
    return Team(*team_inputs(tmp_path, env={"HOME": str(tmp_path)}))


@pytest.fixture
def continue_ports_arguments(continue_team: Team) -> dict:
    clock = FakeClock()
    terminals = FakeTerminals(TerminalCore("0.1.23", 1))
    records = {continue_team: FakeSeatRecord([
        SeatRun("t1", "frey", 1.0, None, "mail", ended_at=2.0, exit_code=0),
        SeatRun("t2", "frey", 3.0, "t1", "restart"),
    ])}
    return dict(
        files=FakeFiles(clock=clock),
        clock=clock,
        home=Path("/home"),
        state=Path("/state"),
        log=Path("/log"),
        session="frey",
        plain=lambda text: text,
        prompt="",
        open_team=lambda *args: None,
        open_panes=lambda *args: None,
        identity_refused=lambda *args: None,
        open_terminals=lambda session: terminals,
        open_seat_record=records.__getitem__,
    )
