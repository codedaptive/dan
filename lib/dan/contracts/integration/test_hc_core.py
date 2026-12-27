# codechi:test zit
import pytest

from dan.model.errors import TerminalError


@pytest.mark.parametrize("operations,expected", [
    pytest.param(("ensure", "ensure"), [True, False], id="ensure-twice"),
    pytest.param(("ensure", "stop", "ensure"), [True, None, True], id="restart-after-stop"),
    pytest.param(("stop", "ensure"), [None, True], id="stop-absent"),
])
def test_hc_core(hc_server, operations, expected):
    core, session = hc_server
    assert [getattr(core, operation)(session) for operation in operations] == expected


def test_hc_core_session_socket(hc_server_live):
    core, session, opener = hc_server_live
    assert core.ensure(session) is True
    assert opener(session).version().generation == 1
    assert core.stop(session) is None
    with pytest.raises(TerminalError) as error:
        opener(session).version()
    assert error.value.kind == "core_unreachable"
