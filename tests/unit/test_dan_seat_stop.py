# codechi:test zut
import pytest

from dan.fakes.terminals import FakeTerminals
from dan.model.terminal_event import TerminalEvent
from dan.seat.stop_seat import stop_seat


class _MissedTerminals(FakeTerminals):
    def events(self, labels=None, machine=None, idle=None):
        return iter([TerminalEvent(1, "missed")])


@pytest.mark.parametrize(
    "code, scenario, expected",
    [
        pytest.param(0, "finished", 0, id="exit-zero"),
        pytest.param(3, "finished", 3, id="exit-three"),
        pytest.param(3, "other-first", 3, id="other-terminal-exits-first"),
        pytest.param(3, "missed", 3, id="missed-finished"),
        pytest.param(3, "stream-end", None, id="stream-ends-without-finished"),
    ],
)
def test_stop_seat(code, scenario, expected):
    received = []

    def on_input(address, text):
        received.append((address, text))
        if text == "/exit\r" and scenario != "stream-end":
            if scenario == "other-first":
                terminals.exit(other, 9)
            terminals.exit(address, code)

    terminals = (_MissedTerminals if scenario == "missed" else FakeTerminals)(on_input=on_input)
    address = terminals.run(
        name="agent-one", cwd="/work/seat", argv=["bash", "/scripts/launch.sh"],
        labels={"dan.team": "team-one", "dan.seat": "agent-one"},
    ).address
    if scenario == "other-first":
        other = terminals.run(
            name="agent-other", cwd="/work/seat", argv=["bash", "/scripts/launch.sh"],
            labels={"dan.team": "team-one", "dan.seat": "agent-one"},
        ).address

    assert stop_seat(terminals, "team-one", "agent-one", address) == expected
    assert received == [(address, "/exit\r")]
