from __future__ import annotations

from typing import TYPE_CHECKING

from .recorded_address import recorded_address

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def listed_seats(terminals: Terminals | None, team: Team, st: dict) -> dict[str, tuple[str, str | None, int]]:
    listed = terminals.list(labels={"dan.team": team.product}) if terminals is not None else ()
    live = {t.address: t for t in listed if t.state == "live"}
    seats: dict[str, tuple[str, str | None, int]] = {}
    for seat in team.sessions():
        address = recorded_address(st.get(seat.key, {}))
        if address is None or address not in live:
            seats[seat.key] = ("absent", None, 0)
            continue
        terminal = live[address]
        seats[seat.key] = (terminal.status.state if terminal.status else "unknown", address, terminal.turn)
    return seats
