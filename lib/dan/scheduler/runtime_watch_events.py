"""Runtime.watch_events: what a tick's terminal events call for, seat by seat."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.errors import TerminalError
from dan.seat.turn_end import TurnEnd

from .recorded_address import recorded_address

if TYPE_CHECKING:
    from dan.model.team import Session
    from dan.model.terminal_event import TerminalEvent
    from dan.ports.terminals import Terminals


def watch_events(self, st: dict, events: list[TerminalEvent]) -> None:
    """The turns of each seat's live run are read (_read_turns). The finished terminal of a seat the loop stopped is
    removed, also when its run is already recorded as ended; a seat that exited on its own keeps its terminal, so what
    it printed can be read. A terminal error other than `not_found` is logged for its seat, and the other seats go on."""
    for s in self.team.sessions():
        rec = st.get(s.key, {})
        address = rec.get("address")
        if not address:
            continue
        try:
            live = recorded_address(rec)
            if live:
                _read_turns(self, s, rec, events, live)
            if rec.get("stopping_at") and _finished(self.terminals, events, address):
                self.terminals.rm(address)
                self.log(f"{s.display}: removed its terminal {address} after it exited")
        except TerminalError as e:
            if e.kind != "not_found":
                self.log(f"{s.display}: terminal {address}: {e}")


def _read_turns(self, seat: Session, rec: dict, events: list[TerminalEvent], address: str) -> None:
    """Log and skip turn events without a state. Each turn that ended at address is recorded in rec["turn"]
    and checked for an API error. rec["turn_of"] is the address that count belongs to. A seat with no counted
    turn starts from its terminal's count, so turns that ended before then are not checked; a new run at another
    address starts at 0, so its first turn is."""
    readable = []
    for event in events:
        if event.terminal == address and event.type == "turn" and event.state is None:
            self.log(f"{seat.display}: terminal {address}: turn {event.turn} event without a state, skipped")
            continue
        readable.append(event)
    if rec.get("turn_of") != address:
        rec["turn"] = self.terminals.get(address).turn if rec.get("turn") is None else 0
        rec["turn_of"] = address
    while end := TurnEnd.read(self.terminals, readable, address, rec["turn"]):
        rec["turn"] = end.turn
        self.check_api_error(seat.key, rec, end)


def _finished(terminals: Terminals, events: list[TerminalEvent], address: str) -> bool:
    return any(terminals.get(address).state == "finished" if event.type == "missed"
               else event.type == "finished" and event.terminal == address for event in events)
