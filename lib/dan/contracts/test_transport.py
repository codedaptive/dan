# codechi:test zit
import time
from uuid import uuid4

import pytest

from dan.model.errors import Refused
from dan.model.seat_run import SeatRun
from dan.ports.terminals import Terminals


def _event(stream, address, predicate, wait):
    deadline = time.monotonic() + 10
    for event in stream:
        if event.terminal == address and predicate(event):
            return event
        if time.monotonic() >= deadline:
            break
    pytest.fail(f"timed out waiting for {wait} on {address}")


def _screen_line(core, address, text):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if text in (line.strip() for line in core.read(address).splitlines()):
            return
        time.sleep(0.05)
    pytest.fail(f"timed out waiting for screen line {text!r} on {address}")


def test_deliver_sends_to_recorded_address(seat_transport, hc_core: Terminals, hc_spawn):
    team = "contract-" + uuid4().hex[:12]
    decoy = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
    other_team = hc_spawn(labels={"dan.team": team + "-other", "dan.seat": "frey"})
    first = hc_spawn()
    runs = [SeatRun(first.address, "frey", 1.0, None, "mail")]
    seat_transport(team, runs).deliver("frey", "[codeteam] hello from contract")
    _screen_line(hc_core, first.address, "[codeteam] hello from contract")
    assert "[codeteam] hello from contract" not in hc_core.read(decoy.address)
    assert "[codeteam] hello from contract" not in hc_core.read(other_team.address)

    stream = hc_core.events(idle=5)
    hc_core.send(first.address, "exit 0")
    _event(stream, first.address, lambda event: event.type == "finished", "first terminal to finish")
    second = hc_spawn()
    runs = [SeatRun(first.address, "frey", 1.0, None, "mail", ended_at=2.0, exit_code=0),
            SeatRun(second.address, "frey", 3.0, first.address, "restart")]
    seat_transport(team, runs).deliver("frey", "second delivery")
    _screen_line(hc_core, second.address, "second delivery")
    assert "second delivery" not in hc_core.read(first.address)
    assert "second delivery" not in hc_core.read(decoy.address)
    assert "second delivery" not in hc_core.read(other_team.address)


@pytest.mark.parametrize("case", ["no-run", "run-ended", "terminal-finished"])
def test_deliver_refuses_absent_seat(seat_transport, hc_core: Terminals, hc_spawn, case):
    team = "contract-" + uuid4().hex[:12]
    term = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
    runs = [] if case == "no-run" else [
        SeatRun(term.address, "frey", 1.0, None, "mail", ended_at=2.0 if case == "run-ended" else None)
    ]
    if case == "terminal-finished":
        stream = hc_core.events(idle=5)
        hc_core.send(term.address, "exit 0")
        _event(stream, term.address, lambda event: event.type == "finished", "terminal to finish")
    with pytest.raises(Refused) as error:
        seat_transport(team, runs).deliver("frey", "hello absent seat")
    assert error.value.code == "not_found"
    if case != "terminal-finished":
        assert "hello absent seat" not in hc_core.read(term.address)


def test_deliver_refuses_with_terminal_error_kind(seat_transport, hc_core: Terminals, hc_spawn):
    team = "contract-" + uuid4().hex[:12]
    term = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "blocked permission")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "blocked", "terminal to become blocked")
    with pytest.raises(Refused) as error:
        seat_transport(team, [SeatRun(term.address, "frey", 1.0, None, "mail")]).deliver("frey", "hello")
    assert error.value.code == "blocked"
