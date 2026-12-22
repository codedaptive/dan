from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dan.model.terminal_event import TerminalEvent
    from dan.ports.terminals import Terminals


@dataclass(frozen=True)
class TurnEnd:
    turn: int
    state: str
    msg: str

    @classmethod
    def read(
        cls, terminals: Terminals, events: Iterable[TerminalEvent], address: str, after_turn: int
    ) -> TurnEnd | None:
        msg = ""
        for event in events:
            if event.type == "missed":
                terminal = terminals.get(address)
                if terminal.turn <= after_turn:
                    continue
                if terminal.status is None:
                    return cls(terminal.turn, "", "")
                return cls(terminal.turn, terminal.status.state, terminal.status.msg)
            if event.terminal != address:
                continue
            if event.type == "status":
                msg = event.status.msg if event.status is not None else ""
            elif event.type == "turn":
                assert event.turn is not None
                if event.turn <= after_turn:
                    continue
                assert event.state is not None
                return cls(event.turn, event.state, msg)
        return None
