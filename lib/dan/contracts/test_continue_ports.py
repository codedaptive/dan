# codechi:test zit
import pytest

from dan.model.terminal_core import TerminalCore
from dan.ports.session import ContinuePorts


@pytest.mark.parametrize(
    "missing",
    [
        pytest.param(None, id="working-ports"),
        pytest.param("open_terminals", id="requires-open-terminals"),
        pytest.param("open_seat_record", id="requires-open-seat-record"),
        pytest.param("draft", id="rejects-draft"),
    ],
)
def test_continue_ports(continue_ports_arguments, continue_team, missing) -> None:
    if missing == "draft":
        continue_ports_arguments["draft"] = lambda *args: None
        with pytest.raises(TypeError, match="draft"):
            ContinuePorts(**continue_ports_arguments)
        return
    if missing is not None:
        del continue_ports_arguments[missing]
        with pytest.raises(TypeError, match=f"missing 1 required keyword-only argument: '{missing}'"):
            ContinuePorts(**continue_ports_arguments)
        return

    ports = ContinuePorts(**continue_ports_arguments)
    terminals = ports.open_terminals({"HC_SOCKET": "socket"})
    assert terminals is not None
    assert terminals.version() == TerminalCore("0.1.23", 1)
    assert ports.open_seat_record(continue_team).live_address("frey") == "t2"
