# codechi:test zut
import pytest

from dan.fakes.seat_record import FakeSeatRecord
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import Refused
from dan.model.seat_run import SeatRun
from dan.model.terminal_core import TerminalCore
from dan.seat.terminals_transport import TerminalsTransport


@pytest.mark.parametrize("started", [pytest.param(True, id="started"), pytest.param(False, id="no-turn")])
def test_deliver_sends_to_recorded_address(started):
    received = []

    def on_input(address, text):
        received.append((address, text))
        if started:
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    terminals.run("decoy", "/tmp", ["bash"], labels={"dan.team": "dan-2x", "dan.seat": "frey"})
    recorded = terminals.run("recorded", "/tmp", ["bash"])
    terminals.report(recorded.address, "idle")
    record = FakeSeatRecord([SeatRun(recorded.address, "frey", 1.0, None, "mail")])

    result = TerminalsTransport(terminals, "dan-2x", record).deliver("frey", "[codeteam] hello")
    assert result is started
    assert received == [(recorded.address, "[codeteam] hello\r")]


@pytest.mark.parametrize(
    "case, code",
    [
        pytest.param("no-run", "not_found", id="no-run"),
        pytest.param("run-ended", "not_found", id="run-ended"),
        pytest.param("address-missing", "not_found", id="address-missing"),
        pytest.param("terminal-finished", "not_found", id="terminal-finished"),
        pytest.param("blocked", "blocked", id="blocked"),
        pytest.param("unsupported-core", "unsupported_core", id="unsupported-core"),
    ],
)
def test_deliver_refuses_absent_seat(case, code):
    received = []
    core = TerminalCore("0.1.22" if case == "unsupported-core" else "0.1.23", 1)
    terminals = FakeTerminals(core=core, on_input=lambda address, text: received.append((address, text)))
    address = "missing"
    if case != "unsupported-core":
        term = terminals.run("seat", "/tmp", ["bash"], labels={"dan.team": "dan-2x", "dan.seat": "frey"})
        if case != "address-missing":
            address = term.address
        if case == "terminal-finished":
            terminals.exit(term.address, 0)
        if case == "blocked":
            terminals.report(term.address, "blocked")
    runs = [] if case == "no-run" else [
        SeatRun(address, "frey", 1.0, None, "mail", ended_at=2.0 if case == "run-ended" else None)
    ]
    with pytest.raises(Refused) as exc:
        TerminalsTransport(terminals, "dan-2x", FakeSeatRecord(runs)).deliver("frey", "[codeteam] hello")
    assert exc.value.code == code
    assert received == []
