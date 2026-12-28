from __future__ import annotations

from collections.abc import Callable, Collection
from typing import TYPE_CHECKING

from dan.model.errors import TerminalError

from .recorded_address import recorded_address

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals
    from dan.team.team import Team


def remove_finished_terminals(terminals: Terminals | None, team: Team, st: dict, named: Collection[str],
                              out: Callable[[str], None]) -> None:
    """Removes each finished terminal of the team, and names each live one whose address is not in `named`."""
    if terminals is None:
        return
    seats = {recorded_address(st.get(s.key, {})): s.display for s in team.sessions()}
    for terminal in terminals.list({"dan.team": team.product}, finished=True):
        name = seats.get(terminal.address, terminal.name)
        if terminal.state != "live":
            try:
                terminals.rm(terminal.address)
            except TerminalError as error:
                out(f"{name}: not removed: {error}")
        elif terminal.address not in named:
            out(f"{name}: still running, not removed")
