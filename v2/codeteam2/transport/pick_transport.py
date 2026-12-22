from dan.ports.panes import Panes
from dan.ports.scheduler import Transport
from dan.ports.terminals import Terminals
from dan.seat.terminals_transport import TerminalsTransport

from .prompt_transport import PromptTransport


def pick_transport(panes: Panes, team: str, terminals: Terminals | None = None) -> Transport:
    if terminals is not None:
        return TerminalsTransport(terminals, team)
    return PromptTransport(panes)
