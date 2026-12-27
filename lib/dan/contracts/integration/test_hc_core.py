# codechi:test zit
from uuid import uuid4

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


@pytest.mark.parametrize("operation", ["list", "get"])
def test_hc_core_stop_ends_terminals(hc_core_terminals, tmp_path, operation):
    core, session, opener = hc_core_terminals
    core.ensure(session)
    terminals = opener(session)
    old = terminals.run(uuid4().hex, str(tmp_path), ["/bin/sleep", "120"])
    core.stop(session)
    with pytest.raises(TerminalError) as error:
        getattr(terminals, operation)(*{"list": (), "get": (old.address,)}[operation])
    assert error.value.kind == "core_unreachable"
    core.ensure(session)
    assert old.address not in [term.address for term in terminals.list() if term.state == "live"]
    assert terminals.run(uuid4().hex, str(tmp_path), ["/bin/sleep", "120"]).state == "live"
