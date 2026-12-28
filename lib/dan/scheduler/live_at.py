from dan.model.terminal import Terminal
from dan.ports.terminals import Terminals

from .terminal_at import terminal_at


def live_at(terminals: Terminals, address: str) -> Terminal | None:
    terminal = terminal_at(terminals, address)
    return terminal if terminal is not None and terminal.state == "live" else None
