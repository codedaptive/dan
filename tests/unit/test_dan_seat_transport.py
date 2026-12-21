# codechi:test zut
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.errors import Refused
from dan.model.terminal_core import TerminalCore
from dan.seat.terminals_transport import TerminalsTransport


class _IncludingFinishedTerminals(FakeTerminals):
    def list(self, labels=None, machine=None):
        prefix = self._scope(machine)
        return [t for t in self._terms.values() if t.address.startswith(prefix)
                and (labels or {}).items() <= t.labels.items()]


@pytest.mark.parametrize(
    "seats, finished_names, expected",
    [
        pytest.param(
            [("orc-b", "other", "orc"), ("builder", "dan-2x", "builder"), ("orc", "dan-2x", "orc")],
            [], [("t3", "[codeteam] hello\r")], id="matching-seat-last",
        ),
        pytest.param(
            [("orc-main", "dan-2x", "orc"), ("builder", "dan-2x", "builder"), ("orc-b", "other", "orc")],
            [], [("t1", "[codeteam] hello\r")], id="terminal-name-differs",
        ),
        pytest.param(
            [("old", "dan-2x", "orc"), ("live", "dan-2x", "orc")],
            ["old"], [("t2", "[codeteam] hello\r")], id="finished-before-live",
        ),
    ],
)
def test_deliver_resolves_team_and_seat_address(seats, finished_names, expected):
    received = []
    terminals = _IncludingFinishedTerminals(on_input=lambda address, text: received.append((address, text)))
    for name, team, seat in seats:
        terminal = terminals.run(name, "/tmp", ["bash"], labels={"dan.team": team, "dan.seat": seat})
        if name in finished_names:
            terminals.exit(terminal.address, 0)

    try:
        result = TerminalsTransport(terminals, "dan-2x").deliver("orc", "[codeteam] hello")
    except Refused as exc:
        result = exc.code
    assert result is None
    assert received == expected


@pytest.mark.parametrize(
    "state, expected",
    [
        pytest.param("missing", "not_found", id="missing"),
        pytest.param("blocked", "blocked", id="blocked"),
        pytest.param("finished", "not_found", id="finished"),
        pytest.param("unsupported", "unsupported_core", id="unsupported-core"),
    ],
)
def test_deliver_refuses_unavailable_seat(state, expected):
    terminals = FakeTerminals(core=TerminalCore("0.1.22" if state == "unsupported" else "0.1.23", 1))
    if state != "unsupported":
        seat = "builder" if state == "missing" else "orc"
        terminal = terminals.run("seat-terminal", "/tmp", ["bash"], labels={"dan.team": "dan-2x", "dan.seat": seat})
        if state == "blocked":
            terminals.report(terminal.address, "blocked")
        elif state == "finished":
            terminals.exit(terminal.address, 0)

    with pytest.raises(Refused) as exc:
        TerminalsTransport(terminals, "dan-2x").deliver("orc", "[codeteam] hello")
    assert exc.value.code == expected
