from dan.model.errors import TerminalError
from dan.model.terminal import Terminal
from dan.ports.terminals import Terminals


def terminal_at(terminals: Terminals, address: str) -> Terminal | None:
    try:
        return terminals.get(address)
    except TerminalError as error:
        if error.kind == "not_found":
            return None
        raise
