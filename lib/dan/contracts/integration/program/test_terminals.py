import pytest

from dan.adapters.terminals import SocketTerminals
from dan.fakes.terminals import FakeTerminals


@pytest.fixture
def hc_opener(hc_core, request):
    if isinstance(hc_core, FakeTerminals):
        return (lambda session: hc_core if session else None), "dan-fake"
    env = request.getfixturevalue("hc_live")[2]
    return (lambda session: SocketTerminals.for_session(session, env)), env["HC_SESSION"]
