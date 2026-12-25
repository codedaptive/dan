from dan.ports.panes import Panes
from dan.ports.scheduler import Transport
from dan.ports.seat_record import SeatRecord
from dan.ports.terminals import Terminals
from dan.seat.terminals_transport import TerminalsTransport

from .prompt_transport import PromptTransport


def pick_transport(panes: Panes, record: SeatRecord, terminals: Terminals | None = None) -> Transport:
    if terminals is not None:
        return TerminalsTransport(terminals, record)
    return PromptTransport(panes)
