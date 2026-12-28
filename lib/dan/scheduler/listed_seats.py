from __future__ import annotations

from typing import TYPE_CHECKING

from .own_terminal import own_terminal
from .recorded_address import recorded_address
from .seat_status import seat_status

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def listed_seats(terminals: Terminals | None, team: Team, st: dict) -> dict[str, tuple[str, str | None, int]]:
    listed = terminals.list(labels={"dan.team": team.product}) if terminals is not None else ()
    live = {t.address: t for t in listed if t.state == "live"}
    seats: dict[str, tuple[str, str | None, int]] = {}
    for seat in team.sessions():
        address = recorded_address(st.get(seat.key, {}))
        terminal = live.get(address)
        if not own_terminal(terminal, team.product, seat.agent):
            seats[seat.key] = ("absent", None, 0)
            continue
        seats[seat.key] = (seat_status(terminal.status), address, terminal.turn)
    return seats
