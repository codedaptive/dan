from dan.model.team import Session
from dan.ports.terminals import Terminals

from .live_at import live_at
from .own_terminal import own_terminal
from .recorded_address import recorded_address


def unknown_owner_line(terminals: Terminals | None, product: str, seat: Session, rec: dict) -> str | None:
    """The line naming the seat's recorded address as an unknown owner: the terminal there is live and labelled for
    another seat or team. None when it is the seat's own or is not running, or there is no recorded address or no
    terminals."""
    address = recorded_address(rec)
    if terminals is None or address is None:
        return None
    terminal = live_at(terminals, address)
    if terminal is None or own_terminal(terminal, product, seat.agent):
        return None
    return f"{seat.display}: unknown owner at {address}; left alone"
