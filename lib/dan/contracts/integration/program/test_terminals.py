import pytest

from dan.adapters.terminals import SocketTerminals
from dan.fakes.terminals import FakeTerminals


@pytest.fixture
def hc_opener(hc_core, request):
    if isinstance(hc_core, FakeTerminals):
        return (lambda environ: hc_core if environ.get("HC_SESSION") else None), {"HC_SESSION": "dan-fake"}
    return SocketTerminals.from_environ, request.getfixturevalue("hc_live")[2]
