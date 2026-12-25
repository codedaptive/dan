from __future__ import annotations

from typing import TYPE_CHECKING

from dan.scheduler.listed_seats import listed_seats

if TYPE_CHECKING:
    from dan.model.team import Session
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def team_seats(terminals: Terminals | None, team: Team,
               st: dict) -> tuple[list[tuple[Session, str, str, int]], list[Session]]:
    """(live, herdr): each seat with a live recorded address as (session, address, status, turn), and each seat with
    no run record, which is still in a herdr pane. A recorded seat with no live address is in neither."""
    listed = listed_seats(terminals, team, st)
    live, herdr = [], []
    for s in team.sessions():
        status, address, turn = listed[s.key]
        if address is not None:
            live.append((s, address, status, turn))
        elif "address" not in st.get(s.key, {}):
            herdr.append(s)
    return live, herdr
