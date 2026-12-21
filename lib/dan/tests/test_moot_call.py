# codechi:test zut
import json

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.ports.moot_call import moot_call


@pytest.mark.parametrize(
    ("response", "delay", "expected"),
    [
        pytest.param(b'{"result":{"structuredContent":{"count":3}}}', 0, {"count": 3}, id="answer"),
        pytest.param(None, 0, None, id="http-404"),
        pytest.param(b'{"result":{"structuredContent":{"count":3}}}', 6, None, id="timeout"),
        pytest.param(b'not json', 0, None, id="bad-json"),
        pytest.param(b'{"result":{"isError":true,"structuredContent":{"count":3}}}', 0, None, id="is-error"),
        pytest.param(b'{"result":{}}', 0, None, id="missing-content"),
        pytest.param(b'{"result":{"structuredContent":[1,2]}}', 0, None, id="non-dict-content"),
    ],
)
def test_moot_call(response, delay, expected):
    net = FakeNet(FakeClock())
    if response is not None:
        net.route("POST", "http://127.0.0.1:4242", response, delay=delay)

    assert moot_call(net, "search", {"query": "example"}) == expected
    if expected is not None:
        method, url, body, headers, timeout = net.requests[0]
        assert method == "POST"
        assert url == "http://127.0.0.1:4242"
        assert json.loads(body) == {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "search", "arguments": {"query": "example"}},
        }
        assert timeout == 5
