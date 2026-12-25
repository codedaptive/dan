from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import TerminalError

if TYPE_CHECKING:
    from dan.model.team import Session
    from dan.ports.seat_record import SeatRecord
    from dan.ports.terminals import Terminals


def team_seats(terminals: Terminals | None, record: SeatRecord, team,
               st: dict, failed: list[tuple[Session, str]] | None = None,
               ) -> tuple[list[tuple[Session, str, str, int]], list[Session]]:
    """(live, herdr): each seat whose recorded address is live in terminals as (session, address, status, turn), the
    status as the terminal reports it, and each seat with no run record, which is still in a herdr pane. A
    recorded seat with no live address is in neither. Nor is one with a live address when terminals is None or its
    lookup raises TerminalError; that one is added to failed, when given, as (session, error)."""
    live, herdr = [], []
    for s in team.sessions():
        if "address" not in st.get(s.key, {}):
            herdr.append(s)
            continue
        if terminals is None and failed is None:
            continue
        if (address := record.live_address(s.agent)) is None:
            continue
        if terminals is None:
            failed.append((s, "no terminals port"))
            continue
        try:
            terminal = terminals.get(address)
        except TerminalError as e:
            if failed is not None:
                failed.append((s, str(e)))
            continue
        if terminal.state == "live":
            live.append((s, address, terminal.status.state if terminal.status else "unknown", terminal.turn))
    return live, herdr
