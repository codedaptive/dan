# codechi:test zut
from dan.model.terminal_core import TerminalCore
from dan.ports.session import ContinuePorts


def test_continue_ports(continue_ports: ContinuePorts) -> None:
    terminals = continue_ports.open_terminals({"HC_SOCKET": "socket"})
    assert terminals is not None
    assert terminals.version() == TerminalCore("0.1.23", 1)
    assert continue_ports.open_seat_record("team").live_address("frey") == "t2"
