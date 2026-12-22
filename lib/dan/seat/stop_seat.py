from __future__ import annotations

from typing import TYPE_CHECKING

from dan.seat.seat_labels import seat_labels

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals

_EXIT_IDLE_S = 60.0


def stop_seat(terminals: Terminals, team: str, agent_name: str, address: str) -> int | None:
    events = terminals.events(labels=seat_labels(team, agent_name), idle=_EXIT_IDLE_S)
    terminals.send(address, "/exit")
    for event in events:
        if event.type == "finished" and event.terminal == address:
            return event.exit_code
        if event.type == "missed":
            terminal = terminals.get(address)
            if terminal.state == "finished":
                return terminal.exit_code
    return None
