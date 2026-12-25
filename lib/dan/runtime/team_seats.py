from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import TerminalError

if TYPE_CHECKING:
    from dan.model.team import Session
    from dan.ports.seat_record import SeatRecord
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def team_seats(terminals: Terminals | None, record: SeatRecord, team: Team,
               st: dict) -> tuple[list[tuple[Session, str, str, int]], list[Session]]:
    """(live, herdr): each seat whose recorded address is live in terminals as (session, address, status, turn), where
    a turn that ended on an error reads idle, and each seat with no run record, which is still in a herdr pane. A
    recorded seat with no live address is in neither."""
    live, herdr = [], []
    for s in team.sessions():
        if "address" not in st.get(s.key, {}):
            herdr.append(s)
            continue
        if terminals is None or (address := record.live_address(s.agent)) is None:
            continue
        try:
            terminal = terminals.get(address)
        except TerminalError:
            continue
        if terminal.state == "live":
            state = terminal.status.state if terminal.status else "unknown"
            live.append((s, address, "idle" if state == "error" else state, terminal.turn))
    return live, herdr
