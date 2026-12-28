from __future__ import annotations

from typing import TYPE_CHECKING

from .unknown_owner_line import unknown_owner_line

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def unknown_owner_lines(terminals: Terminals | None, team: Team, st: dict) -> dict[str, str]:
    """The unknown-owner line of each seat that has one, by seat key."""
    return {s.key: line for s in team.sessions()
            if (line := unknown_owner_line(terminals, team.product, s, st.get(s.key, {})))}
