import pytest

import codeteam2.transport as transport
from codeteam2.transport import pick_transport
from dan.fakes.seat_record import FakeSeatRecord
from dan.fakes.terminals import FakeTerminals
from dan.model.seat_run import SeatRun
from dan.seat.terminals_transport import TerminalsTransport
from dan.testing.scheduler_panes import FakeHerdr


@pytest.mark.parametrize("case", [pytest.param("herdr", id="herdr-default"),
                                  pytest.param("terminals", id="terminals")])
def test_pick_transport(case):
    panes = FakeHerdr({"orc": "idle"})
    sent = []
    terminals = None
    if case == "terminals":
        terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
        terminals.run("orc", "/work", ["bash", "x"], labels={"dan.team": "dan-2x", "dan.seat": "orc"})

    record = FakeSeatRecord([SeatRun("t1", "orc", 10.0, None, "mail")])
    started = pick_transport(panes, record, terminals).deliver("orc", "[codeteam] hello")

    if case == "herdr":
        assert started is True
        assert panes.prompts == [("orc", "[codeteam] hello")]
        assert sent == []
    else:
        assert transport.TerminalsTransport is TerminalsTransport
        assert sent == [("t1", "[codeteam] hello\r")]
        assert panes.prompts == []
