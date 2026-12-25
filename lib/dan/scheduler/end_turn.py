from dan.model.errors import TerminalError
from dan.seat.stop_seat import stop_seat


def end_turn(out, terminals, s, address):
    """Interrupt a session still mid-turn, then /exit, even when the interrupt fails."""
    try:
        terminals.interrupt(address)
    except TerminalError as error:
        out(f"{s.display}: not interrupted: {error}")
    else:
        out(f"{s.display}: interrupted mid-turn, exiting")
    try:
        stop_seat(terminals, address)
    except TerminalError as error:
        out(f"{s.display}: /exit not sent: {error}")
