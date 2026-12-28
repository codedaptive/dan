from dan.model.team import Session
from dan.ports.terminals import Terminals

from .own_terminal import own_terminal
from .recorded_address import recorded_address
from .terminal_at import terminal_at


def unknown_owner_line(terminals: Terminals | None, product: str, seat: Session, rec: dict) -> str | None:
    """The line naming the seat's recorded address as an unknown owner: the terminal there is gone, or is labelled for
    another seat or team. None when it is the seat's own, or there is no recorded address or no terminals."""
    address = recorded_address(rec)
    if terminals is None or address is None or own_terminal(terminal_at(terminals, address), product, seat.agent):
        return None
    return f"{seat.display}: unknown owner at {address}; left alone"
