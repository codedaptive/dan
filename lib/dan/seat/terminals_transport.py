from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import Refused, TerminalError

if TYPE_CHECKING:
    from dan.ports.seat_record import SeatRecord
    from dan.ports.terminals import Terminals


class TerminalsTransport:
    name = "terminals"

    def __init__(self, terminals: Terminals, team: str, record: SeatRecord) -> None:
        self.terminals = terminals
        self.team = team
        self.record = record

    def deliver(self, agent_name: str, text: str) -> bool:
        address = self.record.live_address(agent_name)
        if address is None:
            raise Refused("not_found")
        try:
            if self.terminals.get(address).state != "live":
                raise Refused("not_found")
            sent = self.terminals.send(address, text)
        except TerminalError as e:
            raise Refused(e.kind) from e
        return sent.started is True
