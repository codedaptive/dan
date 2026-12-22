# codechi:test zit
import time
from uuid import uuid4

import pytest

from dan.model.errors import Refused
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


def test_deliver_resolves_labels_on_each_delivery(seat_transport, hc_core: Terminals, hc_spawn):
    team = "contract-" + uuid4().hex[:12]
    labels = {"dan.team": team, "dan.seat": "frey"}
    other_team = hc_spawn(labels={"dan.team": team + "-other", "dan.seat": "frey"})
    other_seat = hc_spawn(labels={"dan.team": team, "dan.seat": "simms"})
    first = hc_spawn(labels=labels)
    transport = seat_transport(team)

    transport.deliver("frey", "first delivery")
    _screen_line(hc_core, first.address, "first delivery")
    assert "first delivery" not in hc_core.read(other_team.address)
    assert "first delivery" not in hc_core.read(other_seat.address)

    stream = hc_core.events(idle=5)
    hc_core.send(first.address, "exit 0")
    _event(stream, first.address, lambda event: event.type == "finished", "first terminal to finish")
    second = hc_spawn(labels=labels)
    transport.deliver("frey", "second delivery")
    _screen_line(hc_core, second.address, "second delivery")
    assert "second delivery" not in hc_core.read(first.address)
    assert "second delivery" not in hc_core.read(other_team.address)
    assert "second delivery" not in hc_core.read(other_seat.address)


@pytest.mark.parametrize("finished", [False, True], ids=["no-terminal", "finished-terminal"])
def test_deliver_refuses_no_live_match(seat_transport, hc_core: Terminals, hc_spawn, finished):
    team = "contract-" + uuid4().hex[:12]
    if finished:
        term = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
        stream = hc_core.events(idle=5)
        hc_core.send(term.address, "exit 0")
        _event(stream, term.address, lambda event: event.type == "finished", "terminal to finish")
    with pytest.raises(Refused) as error:
        seat_transport(team).deliver("frey", "hello")
    assert error.value.code == "not_found"


def test_deliver_sends_exact_text_and_returns_none(seat_transport, hc_core: Terminals, hc_spawn):
    team = "contract-" + uuid4().hex[:12]
    term = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
    result = seat_transport(team).deliver("frey", "[codeteam] hello from contract")
    assert result is None
    _screen_line(hc_core, term.address, "[codeteam] hello from contract")


def test_deliver_refuses_with_terminal_error_kind(seat_transport, hc_core: Terminals, hc_spawn):
    team = "contract-" + uuid4().hex[:12]
    term = hc_spawn(labels={"dan.team": team, "dan.seat": "frey"})
    stream = hc_core.events(idle=5)
    hc_core.send(term.address, "blocked permission")
    _event(stream, term.address, lambda event: event.type == "status" and event.status is not None
           and event.status.state == "blocked", "terminal to become blocked")
    with pytest.raises(Refused) as error:
        seat_transport(team).deliver("frey", "hello")
    assert error.value.code == "blocked"
