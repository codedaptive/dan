from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import Refused, TerminalError
from dan.seat.seat_labels import seat_labels

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals


class TerminalsTransport:
    name = "terminals"

    def __init__(self, terminals: Terminals, team: str) -> None:
        self.terminals = terminals
        self.team = team

    def deliver(self, agent_name: str, text: str) -> None:
        try:
            for terminal in self.terminals.list(labels=seat_labels(self.team, agent_name)):
                if terminal.state == "live":
                    self.terminals.send(terminal.address, text)
                    return
        except TerminalError as e:
            raise Refused(e.kind) from e
        raise Refused("not_found")
