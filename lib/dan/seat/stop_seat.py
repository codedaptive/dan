from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals


def stop_seat(terminals: Terminals, address: str) -> None:
    terminals.send(address, "/exit")
