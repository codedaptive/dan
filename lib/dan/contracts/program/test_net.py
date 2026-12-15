"""Exercise urllib request construction, responses and failures over an in-memory HTTP handler."""
from email.message import Message
from io import BytesIO
from urllib.request import HTTPHandler, ProxyHandler, build_opener
from urllib.response import addinfourl

import pytest

from dan.adapters.net import HttpNet
from dan.fakes.clock import FakeClock
from dan.fakes.net import FakeNet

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
