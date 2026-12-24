"""Exercise urllib request construction, responses and failures over an in-memory HTTP handler."""
from email.message import Message
from io import BytesIO
from urllib.error import URLError
from urllib.request import HTTPHandler, ProxyHandler, build_opener
from urllib.response import addinfourl

import pytest

from dan.adapters.net import HttpNet
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet
from dan.model.errors import NetworkError

ROUTES = {("POST", "/rpc"): (b'{"ok":true}', 200, 0), ("GET", "/rpc"): (b"\xff", 200, 0),
          ("GET", "/slow"): (b"late", 200, 0.2), ("POST", "/bad"): (b"", 503, 0)}


class Handler(HTTPHandler):
    def __init__(self):
        super().__init__()
        self.received = []

    def http_open(self, request):
        method, path = request.get_method(), request.selector
        headers = Message()
        for key, value in request.header_items():
            headers[key] = value
        self.received.append((method, path, request.data, headers))
        payload, status, delay = ROUTES.get((method, path), (b"", 404, 0))
        if delay > request.timeout:
            raise TimeoutError("timed out")
        reply = addinfourl(BytesIO(payload), Message(), request.full_url, status)
        reply.msg = str(status)
        return reply


@pytest.fixture(params=["http", "memory"])
def endpoint(request):
    url = "http://localhost"
    if request.param == "memory":
        net = FakeNet(FakeClock())
        for (method, path), (body, status, delay) in ROUTES.items():
            net.route(method, url + path, body, status=status, delay=delay)
        return net, url, net.requests
    handler = Handler()
    opener = build_opener(ProxyHandler({}), handler)
    return HttpNet(opener.open), url, handler.received


@pytest.fixture
def transport(endpoint):
    return endpoint[0]


@pytest.mark.parametrize(
    ("failure", "timeout"),
    [
        pytest.param(URLError(TimeoutError("timed out")), True, id="url-timeout"),
        pytest.param(ConnectionRefusedError(), False, id="connection-refused"),
        pytest.param(URLError(ConnectionRefusedError()), False, id="url-connection-refused"),
    ],
)
def test_http_net_transport_error(failure, timeout):
    def open_url(request, timeout):
        raise failure

    with pytest.raises(NetworkError) as error:
        HttpNet(open_url).get("http://localhost", timeout=1)
    assert error.value.timeout is timeout
